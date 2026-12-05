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
    """Last price, the most recent completed cash session, and the overnight range since it.

    The prior session is the latest 9:30-16:00 ET session that has already closed when
    the last bar printed. The overnight range runs from the 18:00 ET Globex reopen after
    that session up to the next 9:30 open. When the engine runs after the close (or on a
    weekend), there is no overnight range yet and those fields are left out.
    """
    path = RAW / "nq_intraday.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path, index_col="time")
    df.index = pd.to_datetime(df.index, utc=True).tz_convert(ET)
    if df.empty:
        return None
    last_ts = df.index[-1]
    out = {"last": r(df["Close"].iloc[-1]), "last_time": last_ts.isoformat()}

    t = df.index.time
    rth = df[(df.index.weekday < 5) & (t >= time(9, 30)) & (t < time(16, 0))]
    closed_days = sorted({d for d in rth.index.date
                          if last_ts >= pd.Timestamp(datetime.combine(d, time(16, 0)), tz=ET)})
    if not closed_days:
        return out
    day = closed_days[-1]
    session = rth[rth.index.date == day]
    out.update({"prior_rth_date": day.isoformat(), "prior_rth_high": r(session["High"].max()),
                "prior_rth_low": r(session["Low"].min()), "prior_rth_close": r(session["Close"].iloc[-1])})

    reopen = pd.Timestamp(datetime.combine(day, time(18, 0)), tz=ET)
    next_day = day + timedelta(days=1)
    while next_day.weekday() >= 5:
        next_day += timedelta(days=1)
    next_open = pd.Timestamp(datetime.combine(next_day, time(9, 30)), tz=ET)
    overnight = df[(df.index >= reopen) & (df.index < next_open)]
    if not overnight.empty:
        out.update({"overnight_high": r(overnight["High"].max()), "overnight_low": r(overnight["Low"].min())})
    return out


def fred_panel():
    path = RAW / "fred.csv"
    if not path.exists():
        return None
    fred = pd.read_csv(path, index_col="date").sort_index()
    rows = []
    for sid, name in config.FRED_SERIES.items():
        if sid not in fred.columns:
            continue
        s = fred[sid].dropna()
        if len(s) < 2:
            continue
        as_of = str(s.index[-1])
        age = (datetime.now(ET).date() - datetime.strptime(as_of, "%Y-%m-%d").date()).days
        rows.append({"id": sid, "name": name, "value": r(s.iloc[-1]), "as_of": as_of,
                     "change_bp": r((s.iloc[-1] - s.iloc[-2]) * 100, 0), "stale": age > 10})
    return rows


def semis_panel(close):
    rows = []
    for sym in config.SEMIS_WATCH:
        s = change_series(close, sym)
        if s is not None and len(s):
            rows.append({"symbol": sym, "change": r(s.iloc[-1]), "as_of": str(s.index[-1])})
    return rows


def relative_panel(close, symbols):
    """Each ETF's return minus SPY's return over 1D/1W/1M/3M/1Y, in percentage points."""
    bench = close[config.BENCHMARK].dropna() if config.BENCHMARK in close.columns else None
    rows = []
    for sym, name in symbols.items():
        if sym not in close.columns or bench is None:
            continue
        s = close[sym].dropna()
        row = {"symbol": sym, "name": name, "as_of": str(s.index[-1]) if len(s) else None}
        for label, n in config.WINDOWS.items():
            if len(s) > n and len(bench) > n:
                rx = s.iloc[-1] / s.iloc[-1 - n] - 1
                rb = bench.iloc[-1] / bench.iloc[-1 - n] - 1
                row[label] = r((rx - rb) * 100)
            else:
                row[label] = None
        rows.append(row)
    return rows


def yield_curve_panel():
    path = RAW / "fred.csv"
    if not path.exists():
        return None
    fred = pd.read_csv(path, index_col="date").sort_index()
    points = []
    for sid, label in config.YIELD_CURVE.items():
        if sid not in fred.columns:
            continue
        s = fred[sid].dropna()
        if s.empty:
            continue
        month_ago = s.iloc[-22] if len(s) > 21 else None
        points.append({"tenor": label, "id": sid, "value": r(s.iloc[-1]), "month_ago": r(month_ago),
                       "as_of": str(s.index[-1])})
    return points or None


def rvol_panel(close, volume, ndx):
    """Relative volume = last day's volume / average of the previous RVOL_DAYS days."""
    def rvol(sym):
        if volume is None or sym not in volume.columns:
            return None
        v = volume[sym].dropna()
        v = v[v > 0]
        if len(v) < config.RVOL_DAYS + 1:
            return None
        avg = v.iloc[-(config.RVOL_DAYS + 1):-1].mean()
        return float(v.iloc[-1] / avg) if avg else None

    def last_change(sym):
        s = change_series(close, sym)
        return float(s.iloc[-1]) if s is not None and len(s) else None

    semis = []
    for sym in config.SEMIS_WATCH:
        rv, ch = rvol(sym), last_change(sym)
        if rv is not None:
            semis.append({"symbol": sym, "rvol": r(rv), "change": r(ch)})
    heavy_down, heavy_up, movers = 0, 0, []
    for sym in ndx:
        rv, ch = rvol(sym), last_change(sym)
        if rv is None or ch is None:
            continue
        if rv >= config.HEAVY_RVOL:
            heavy_down += ch < 0
            heavy_up += ch > 0
        movers.append({"symbol": sym, "rvol": r(rv), "change": r(ch)})
    movers.sort(key=lambda m: m["rvol"], reverse=True)
    if heavy_down > 2 * max(heavy_up, 1) and heavy_down >= 10:
        read = "Heavy-volume selling across many Nasdaq-100 stocks: closer to broad liquidation"
    elif heavy_down > heavy_up and heavy_down >= 5:
        read = "Some heavy-volume selling, but concentrated: selective, not capitulation"
    elif heavy_up > heavy_down and heavy_up >= 5:
        read = "Heavy volume is mostly on up moves: buyers are in control"
    else:
        read = "Volume is mostly normal: no sign of forced buying or selling"
    return {"semis": semis, "ndx_heavy_down": int(heavy_down), "ndx_heavy_up": int(heavy_up),
            "ndx_top": movers[:12], "read": read, "threshold": config.HEAVY_RVOL}


def valuations_panel():
    path = RAW / "valuations.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    rows = [{"symbol": k, "forward_pe": r(v.get("forward_pe"), 1), "forward_label": v.get("forward_label"),
             "trailing_pe": r(v.get("trailing_pe"), 1), "peg": r(v.get("peg"), 2)}
            for k, v in data.items() if v.get("forward_pe") is not None or v.get("peg") is not None]
    return rows or None


def feature_snapshot(layers, factors, sectors, curve, volume_panel, breadth):
    """Every number we track today, saved to history so we can later test which ones predicted NQ."""
    f = {}
    for l in layers:
        for i in l["inputs"]:
            f[f"{l['key']}:{i['name']}:move"] = i["change"]
            f[f"{l['key']}:{i['name']}:z"] = i["z"]
        f[f"layer:{l['key']}"] = l["score"]
    for row in (factors or []):
        f[f"factor:{row['symbol']}:1D"] = row.get("1D")
        f[f"factor:{row['symbol']}:1M"] = row.get("1M")
    for row in (sectors or []):
        f[f"sector:{row['symbol']}:1D"] = row.get("1D")
        f[f"sector:{row['symbol']}:1M"] = row.get("1M")
    pts = {p["tenor"]: p["value"] for p in (curve or [])}
    if pts.get("10Y") is not None and pts.get("2Y") is not None:
        f["curve:2s10s"] = r(pts["10Y"] - pts["2Y"])
    if pts.get("10Y") is not None and pts.get("3M") is not None:
        f["curve:3m10y"] = r(pts["10Y"] - pts["3M"])
    if volume_panel:
        f["volume:ndx_heavy_down"] = volume_panel["ndx_heavy_down"]
        f["volume:ndx_heavy_up"] = volume_panel["ndx_heavy_up"]
    if breadth and breadth.get("total"):
        f["breadth:up_share"] = r(breadth["up"] / breadth["total"] * 100, 1)
    return {k: v for k, v in f.items() if v is not None}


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
    try:
        volume = load_daily("volume")
    except FileNotFoundError:
        volume = None
    now_et = datetime.now(ET)
    warnings = []
    ndx = meta.get("ndx_tickers") or config.NDX_FALLBACK
    if meta.get("ndx_source") == "fallback":
        warnings.append("Breadth uses a partial Nasdaq-100 list (the online member list was unreachable)")
    for sym in meta.get("missing_symbols", []):
        warnings.append(f"No data downloaded for {sym}")
    if not meta.get("fred"):
        warnings.append("FRED data missing: add FRED_API_KEY to .env (or the GitHub secret)")

    layers = score_layers(close, ndx, now_et.date(), warnings)
    score, agree, n, divergence = composite(layers)
    label = label_for(score)
    _, breadth_latest = breadth_series(close, ndx)
    factors = relative_panel(close, config.FACTORS)
    sectors = relative_panel(close, config.SECTORS)
    curve = yield_curve_panel()
    vol_panel = rvol_panel(close, volume, ndx)

    rates_panel = fred_panel()
    for row in rates_panel or []:
        if row["stale"]:
            warnings.append(f"FRED's {row['name']} stopped updating on {row['as_of']}; shown greyed out")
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
        "rates": rates_panel,
        "nq": nq_levels(),
        "factors": factors,
        "sectors": sectors,
        "yield_curve": curve,
        "volume": vol_panel,
        "valuations": valuations_panel(),
        "warnings": warnings,
    }
    import extras  # noqa: PLC0415

    def dt(frame):
        f = frame.copy()
        f.index = pd.to_datetime(f.index)
        return f

    try:
        high, low = load_daily("high"), load_daily("low")
        extra = extras.build(RAW, dt(close), dt(high), dt(low), dt(opens), session_date(now_et), today["nq"])
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Extra panels failed ({exc})")
        extra = {}
    today.update(extra)
    try:
        ev_path = OUT / "events.json"
        events = json.loads(ev_path.read_text()) if ev_path.exists() else {}
        today["unpriced_lens"] = extras.unpriced_lens(dt(close), today, extra, events, session_date(now_et))
        extras.publish_unpriced(OUT)
    except Exception as exc:  # noqa: BLE001
        print(f"  ! UNPRICED lens failed ({exc})")
    (OUT / "today.json").write_text(json.dumps(today, indent=1))
    rf, wr = extra.get("range_forecast") or {}, extra.get("weekly_regime") or {}
    entry = {"date": today["for_date"], "score": today["score"], "label": label,
             "layers": {l["key"]: l["score"] for l in layers},
             "features": feature_snapshot(layers, factors, sectors, curve, vol_panel, breadth_latest),
             "models": {"expected_range_pct": rf.get("pct"), "movement_risk": rf.get("label"),
                        "weekly_regime": wr.get("label"), "weekly_score": wr.get("score")}}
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
