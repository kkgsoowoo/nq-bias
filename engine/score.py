"""
Step 2 of the engine: turn the raw data into today's bias.

    python engine/score.py

Reads raw/ (made by fetch.py) and writes:
  docs/data/today.json    everything the website shows for today
  docs/data/history.json  one line per day: the bias and what QQQ did that session
"""
import json
import math
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import config

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
OUT = ROOT / "docs" / "data"
ET = ZoneInfo("America/New_York")


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------
def load_daily(field):
    path = RAW / f"daily_{field}.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run fetch.py first.")
    return pd.read_csv(path, index_col="date")


def load_meta():
    path = RAW / "meta.json"
    return json.loads(path.read_text()) if path.exists() else {}


# ---------------------------------------------------------------------------
# Building each input's series of daily moves
# ---------------------------------------------------------------------------
def change_series(close, symbol):
    """Daily % change of one symbol, using only the days that symbol actually traded."""
    if symbol not in close.columns:
        return None
    s = close[symbol].dropna()
    if len(s) < 2:
        return None
    return ((s / s.shift(1) - 1) * 100).dropna()


def breadth_series(close, tickers):
    """Each day: (share of Nasdaq-100 stocks up) minus 50, in percentage points."""
    cols = [t for t in tickers if t in close.columns]
    if len(cols) < 20:
        return None, None
    px = close[cols]
    chg = px / px.shift(1) - 1
    chg = chg.iloc[1:]
    up = (chg > 0).sum(axis=1)
    down = (chg < 0).sum(axis=1)
    counted = chg.notna().sum(axis=1)
    good_days = counted >= 0.8 * counted.max()
    share = (up / (up + down).where(lambda x: x > 0) * 100 - 50)[good_days].dropna()
    last_day = share.index[-1] if len(share) else None
    latest = None
    if last_day is not None:
        latest = {"date": last_day, "up": int(up[last_day]), "down": int(down[last_day]),
                  "total": int(counted[last_day])}
    return share, latest


def input_series(inp, close, ndx):
    kind = inp["kind"]
    if kind == "pct":
        return change_series(close, inp["symbol"]), "%"
    if kind == "spread":
        a, b = change_series(close, inp["symbol"]), change_series(close, inp["vs"])
        if a is None or b is None:
            return None, "pts"
        return (a - b).dropna(), "pts"
    if kind == "basket":
        parts = [change_series(close, s) for s in inp["symbols"]]
        parts = [p for p in parts if p is not None]
        if not parts:
            return None, "%"
        df = pd.concat(parts, axis=1)
        need = max(1, len(parts) // 2 + 1)
        return df[df.notna().sum(axis=1) >= need].mean(axis=1), "%"
    if kind == "breadth":
        s, _ = breadth_series(close, ndx)
        return s, "pts"
    raise ValueError(f"Unknown input kind: {kind}")


def zscore(series):
    """How unusual the latest move is versus the previous LOOKBACK_DAYS moves."""
    if series is None or len(series) < config.MIN_HISTORY + 1:
        return None, None
    last = float(series.iloc[-1])
    hist = series.iloc[-(config.LOOKBACK_DAYS + 1):-1]
    sd = float(hist.std())
    if not sd or math.isnan(sd):
        return None, None
    raw = (last - float(hist.mean())) / sd
    return raw, max(-config.Z_CLIP, min(config.Z_CLIP, raw))


def r(x, n=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), n)


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
def label_for(score):
    if score is None:
        return "No score"
    if score > config.LONG_THRESHOLD:
        return "Long bias"
    if score < config.SHORT_THRESHOLD:
        return "Short bias"
    return "Neutral"


def score_layers(close, ndx, today, warnings):
    layers = []
    for layer in config.LAYERS:
        rows, oriented = [], []
        for inp in layer["inputs"]:
            series, unit = input_series(inp, close, ndx)
            raw_z, z = zscore(series)
            if z is None:
                warnings.append(f"{inp['name']}: not enough data, left out of the score")
                rows.append({"name": inp["name"], "good": inp["good"], "change": None, "unit": unit,
                             "z": None, "as_of": None})
                continue
            as_of = str(series.index[-1])
            age = (today - datetime.strptime(as_of, "%Y-%m-%d").date()).days
            if age > config.STALE_DAYS:
                warnings.append(f"{inp['name']}: latest data is from {as_of}, check the source")
            if abs(raw_z) > 5:
                warnings.append(f"{inp['name']}: moved {raw_z:+.1f} standard deviations, check it's real")
            oz = z * inp["sign"]
            oriented.append(oz)
            rows.append({"name": inp["name"], "good": inp["good"], "change": r(series.iloc[-1]),
                         "unit": unit, "z": r(oz, 1), "as_of": as_of})
        layer_score = sum(oriented) / len(oriented) if oriented else None
        layers.append({"key": layer["key"], "name": layer["name"], "question": layer["question"],
                       "weight": layer["weight"], "score": r(layer_score), "inputs": rows})
    return layers


def composite(layers):
    scored = [l for l in layers if l["score"] is not None]
    if not scored:
        return None, 0, 0, None
    total_w = sum(l["weight"] for l in scored)
    score = sum(l["score"] * l["weight"] for l in scored) / total_w
    sign = (score > 0) - (score < 0)
    agree = sum(1 for l in scored if abs(l["score"]) >= 0.3 and ((l["score"] > 0) - (l["score"] < 0)) == sign)
    divergence = None
    semis = next((l for l in scored if l["key"] == "semis"), None)
    others = [l["score"] for l in scored if l["key"] != "semis"]
    if semis and others:
        rest = sum(others) / len(others)
        if abs(semis["score"]) >= 1 and abs(rest) >= 0.3 and (semis["score"] > 0) != (rest > 0):
            divergence = "Semis disagree with the macro layers, so confidence is lower"
    return score, agree, len(scored), divergence


def summary_text(label, score, layers, agree, n, divergence):
    scored = [l for l in layers if l["score"] is not None]
    if not scored:
        return "Not enough data to score today."
    best = max(scored, key=lambda l: l["score"])
    worst = min(scored, key=lambda l: l["score"])
    text = (f"{label} ({score:+.2f}). Best layer for NQ: {best['name']} ({best['score']:+.2f}). "
            f"Worst: {worst['name']} ({worst['score']:+.2f}). {agree} of {n} layers agree.")
    if divergence:
        text += f" {divergence}."
    return text


# ---------------------------------------------------------------------------
# Panels shown on the site
# ---------------------------------------------------------------------------
def nq_levels():
    path = RAW / "nq_intraday.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path, index_col="time")
    df.index = pd.to_datetime(df.index, utc=True).tz_convert(ET)
    if df.empty:
        return None
    last_ts = df.index[-1]
    # Globex session starts 18:00 ET the evening before
    start = last_ts.replace(hour=18, minute=0, second=0, microsecond=0)
    if last_ts < start:
        start -= timedelta(days=1)
    while start.weekday() == 5:  # no Saturday session
        start -= timedelta(days=1)
    rth_open_today = (start + timedelta(days=1)).replace(hour=9, minute=30)
    overnight = df[(df.index >= start) & (df.index < rth_open_today)]
    before = df[df.index < start]
    t = before.index.time
    rth = before[(t >= time(9, 30)) & (t < time(16, 0))]
    out = {"last": r(df["Close"].iloc[-1]), "last_time": last_ts.isoformat()}
    if not rth.empty:
        day = rth.index[-1].date()
        session = rth[rth.index.date == day]
        out.update({"prior_rth_date": day.isoformat(), "prior_rth_high": r(session["High"].max()),
                    "prior_rth_low": r(session["Low"].min()), "prior_rth_close": r(session["Close"].iloc[-1])})
    if not overnight.empty:
        out.update({"overnight_high": r(overnight["High"].max()), "overnight_low": r(overnight["Low"].min())})
    return out


def fred_panel():
    path = RAW / "fred.csv"
    if not path.exists():
        return None
    fred = pd.read_csv(path, index_col="date")
    rows = []
    for sid, name in config.FRED_SERIES.items():
        if sid not in fred.columns:
            continue
        s = fred[sid].dropna()
        if len(s) < 2:
            continue
        rows.append({"id": sid, "name": name, "value": r(s.iloc[-1]), "as_of": str(s.index[-1]),
                     "change_bp": r((s.iloc[-1] - s.iloc[-2]) * 100, 0)})
    return rows


def semis_panel(close):
    rows = []
    for sym in config.SEMIS_WATCH:
        s = change_series(close, sym)
        if s is not None and len(s):
            rows.append({"symbol": sym, "change": r(s.iloc[-1]), "as_of": str(s.index[-1])})
    return rows


# ---------------------------------------------------------------------------
# History: the bias each day, and what QQQ did that session
# ---------------------------------------------------------------------------
def update_history(entry, opens, closes, now_et):
    path = OUT / "history.json"
    history = json.loads(path.read_text()) if path.exists() else []
    history = [h for h in history if not h.get("demo")]           # drop demo rows
    history = [h for h in history if h["date"] != entry["date"]]   # re-runs replace the day
    history.append(entry)
    history.sort(key=lambda h: h["date"])
    sym = config.OUTCOME_SYMBOL
    for h in history:
        if h.get("outcome") is not None or sym not in closes.columns:
            continue
        d = h["date"]
        finished = d < now_et.date().isoformat() or now_et.time() >= time(16, 15)
        if not finished or d not in closes.index:
            continue
        o, c = opens.at[d, sym], closes.at[d, sym]
        if pd.isna(o) or pd.isna(c) or not o:
            continue
        h["outcome"] = r((c / o - 1) * 100)
        if h["label"] == "Long bias":
            h["hit"] = h["outcome"] > 0
        elif h["label"] == "Short bias":
            h["hit"] = h["outcome"] < 0
        else:
            h["hit"] = None
    history = history[-250:]
    path.write_text(json.dumps(history, indent=1))
    return history


def session_date(now_et):
    """The NQ cash session this bias is for: today before 4 PM New York time, otherwise the next weekday."""
    d = now_et.date()
    if now_et.time() >= time(16, 0) or d.weekday() >= 5:
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    return d


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = load_meta()
    close, opens = load_daily("close"), load_daily("open")
    now_et = datetime.now(ET)
    warnings = []
    ndx = meta.get("ndx_tickers") or config.NDX_FALLBACK
    if meta.get("ndx_source") == "fallback":
        warnings.append("Breadth uses a partial Nasdaq-100 list (Wikipedia was unreachable)")
    for sym in meta.get("missing_symbols", []):
        warnings.append(f"No data downloaded for {sym}")
    if not meta.get("fred"):
        warnings.append("FRED data missing: add FRED_API_KEY to .env (or the GitHub secret)")

    layers = score_layers(close, ndx, now_et.date(), warnings)
    score, agree, n, divergence = composite(layers)
    label = label_for(score)
    _, breadth_latest = breadth_series(close, ndx)

    today = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "for_date": session_date(now_et).isoformat(),
        "demo": False,
        "score": r(score),
        "label": label,
        "agree": agree,
        "layers_scored": n,
        "divergence": divergence,
        "summary": summary_text(label, score, layers, agree, n, divergence),
        "layers": layers,
        "breadth": dict(breadth_latest or {}, source=meta.get("ndx_source")),
        "semis": semis_panel(close),
        "rates": fred_panel(),
        "nq": nq_levels(),
        "warnings": warnings,
    }
    (OUT / "today.json").write_text(json.dumps(today, indent=1))
    entry = {"date": today["for_date"], "score": today["score"], "label": label,
             "layers": {l["key"]: l["score"] for l in layers}}
    update_history(entry, opens, close, now_et)
    print(f"Bias for {today['for_date']}: {label} ({today['score']})")
    print(f"  {today['summary']}")
    if warnings:
        print(f"  {len(warnings)} warning(s):")
        for w in warnings:
            print(f"   - {w}")
    print("  Saved docs/data/today.json and docs/data/history.json")
    return today


if __name__ == "__main__":
    main()
