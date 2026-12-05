"""
Extra context and the two backtested models (see research/REPORT.md):

  - expected NQ range today (movement risk), from volatility, recent ranges and the overnight tape
  - weekly regime, from financial conditions, real yields, term premium, the dollar and credit
  - liquidity and plumbing (Fed balance sheet, reserves, Treasury cash, reverse repo, SOFR)
  - global overnight tape (Asia, Europe, currencies, commodities, bitcoin)
  - positioning (CFTC) and sentiment (CNN Fear & Greed)

Every fetch here fails softly: if a source is down, its panel is left out and the rest still runs.
"""
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import config

ROOT = Path(__file__).resolve().parent.parent
BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124 Safari/537.36",
           "Accept": "application/json, text/plain, */*"}


def r(x, n=2):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return round(x, n)


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------
def fetch_cftc(raw):
    try:
        resp = requests.get(f"https://publicreporting.cftc.gov/resource/{config.CFTC_DATASET}.json",
                            params={"$where": f"cftc_contract_market_code='{config.CFTC_NQ_CODE}'",
                                    "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": 200},
                            timeout=40)
        resp.raise_for_status()
        rows = resp.json()
        (raw / "cftc.json").write_text(json.dumps(rows))
        print(f"  CFTC: {len(rows)} weekly reports")
    except Exception as exc:  # noqa: BLE001
        print(f"  ! CFTC positioning failed ({exc})")


def fetch_fear_greed(raw):
    try:
        resp = requests.get("https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
                            headers=BROWSER, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        (raw / "fear_greed.json").write_text(json.dumps(data.get("fear_and_greed", {})))
        print(f"  Fear & Greed: {data.get('fear_and_greed', {}).get('score')}")
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Fear & Greed failed ({exc})")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def load_research():
    path = ROOT / config.RESEARCH_RESULTS
    if not path.exists():
        return None
    return json.loads(path.read_text())


def load_fred(raw):
    path = raw / "fred.csv"
    if not path.exists():
        return None
    fred = pd.read_csv(path, index_col="date")
    fred.index = pd.to_datetime(fred.index)
    return fred.sort_index()


def before(series, day):
    """Values dated before the session date (yesterday's close and earlier)."""
    s = series.dropna()
    return s[s.index < pd.Timestamp(day)]


def third_friday(y, m):
    d = date(y, m, 15)
    return d + timedelta(days=(4 - d.weekday()) % 7)


def is_month_end(day):
    """Last two weekdays of the month (holidays ignored)."""
    nxt = day + timedelta(days=1)
    count = 0
    while nxt.month == day.month:
        if nxt.weekday() < 5:
            count += 1
        nxt += timedelta(days=1)
    return count < 2


def to_bn(s):
    """H.4.1 series come in millions; reverse repo comes in billions. Return billions."""
    s = s.dropna()
    if s.empty:
        return s
    return s / 1000 if s.median() > 50_000 else s


# ---------------------------------------------------------------------------
# Model 1: expected range today
# ---------------------------------------------------------------------------
def range_forecast(close, high, low, opens, day, nq, research):
    model = (research or {}).get("models", {}).get("movement_risk_range")
    if not model:
        return None
    coef, means = model["coef"], model["feature_means"]

    def col(sym, frame=close):
        return frame[sym] if sym in frame.columns else pd.Series(dtype="float64")

    q_rng = ((col("QQQ", high) - col("QQQ", low)) / col("QQQ", opens)).dropna()
    q_rng = before(q_rng, day)
    vix, vix3m, vxn, move = (before(col(s), day) for s in ("^VIX", "^VIX3M", "^VXN", "^MOVE"))
    x, used = {}, {}

    def put(name, value, shown=None):
        if value is None or (isinstance(value, float) and (math.isnan(value) or math.isinf(value))):
            x[name] = means[name]
            used[name] = None
        else:
            x[name] = value
            used[name] = shown if shown is not None else value

    put("vix_lvl", math.log(vix.iloc[-1]) if len(vix) else None, r(vix.iloc[-1]) if len(vix) else None)
    put("rng_prev", math.log(q_rng.iloc[-1] + 1e-4) if len(q_rng) else None, r(q_rng.iloc[-1] * 100) if len(q_rng) else None)
    put("rng_avg5", math.log(q_rng.iloc[-5:].mean() + 1e-4) if len(q_rng) >= 5 else None,
        r(q_rng.iloc[-5:].mean() * 100) if len(q_rng) >= 5 else None)
    put("rng_avg20", math.log(q_rng.iloc[-20:].mean() + 1e-4) if len(q_rng) >= 20 else None,
        r(q_rng.iloc[-20:].mean() * 100) if len(q_rng) >= 20 else None)
    overnight = None
    if nq and nq.get("last") and nq.get("prior_rth_close"):
        overnight = nq["last"] / nq["prior_rth_close"] - 1
    put("abs_gap", math.log(abs(overnight) + 1e-4) if overnight is not None else None,
        r(overnight * 100) if overnight is not None else None)
    ts = vix.iloc[-1] / vix3m.iloc[-1] if len(vix) and len(vix3m) else None
    put("vix_ts", ts, r(ts, 3) if ts else None)
    put("move_lvl", math.log(move.iloc[-1]) if len(move) else None, r(move.iloc[-1], 1) if len(move) else None)
    vv = vxn.iloc[-1] / vix.iloc[-1] if len(vxn) and len(vix) else None
    put("vxn_vix", vv, r(vv, 3) if vv else None)
    put("monday", float(day.weekday() == 0))
    put("friday", float(day.weekday() == 4))
    opex = day == third_friday(day.year, day.month)
    put("opex_day", float(opex))
    put("month_end", float(is_month_end(day)))
    asia = []
    for sym in config.ASIA_FOR_RANGE:
        s = col(sym).dropna()
        if len(s) >= 2 and s.index[-1] == pd.Timestamp(day):
            asia.append(s.iloc[-1] / s.iloc[-2] - 1)
        else:
            asia.append(0.0)
    asia_ready = any(v != 0.0 for v in asia)
    put("asia_abs", abs(float(np.mean(asia))) if asia_ready else None,
        r(float(np.mean(asia)) * 100) if asia_ready else None)

    logp = coef["intercept"] + sum(coef[k] * x[k] for k in model["features"] if k in coef)
    mid = math.exp(logp + model.get("resid_q50", 0.0))
    lo, hi = math.exp(logp + model["resid_q10"]), math.exp(logp + model["resid_q90"])
    qs = (research.get("tables") or {}).get("range_daily_pct_quantiles") or {}
    label = "normal"
    if qs:
        if mid < qs["0.25"]:
            label = "low"
        elif mid < qs["0.75"]:
            label = "normal"
        elif mid < qs["0.9"]:
            label = "high"
        else:
            label = "very high"
    ref = nq.get("last") or nq.get("prior_rth_close") if nq else None
    out = {
        "session_date": day.isoformat(), "label": label,
        "pct": r(mid * 100), "pct_low": r(lo * 100), "pct_high": r(hi * 100),
        "points": r(mid * ref, 0) if ref else None, "points_low": r(lo * ref, 0) if ref else None,
        "points_high": r(hi * ref, 0) if ref else None, "ref_price": ref,
        "inputs": {
            "VIX": used.get("vix_lvl"), "VIX / VIX3M": used.get("vix_ts"), "MOVE (bond volatility)": used.get("move_lvl"),
            "VXN / VIX": used.get("vxn_vix"), "Yesterday's QQQ range %": used.get("rng_prev"),
            "5-day average range %": used.get("rng_avg5"), "NQ overnight move %": used.get("abs_gap"),
            "Asia average move %": used.get("asia_abs"),
        },
        "asia_ready": asia_ready,
        "opex_day": opex,
        "record": {"oos_corr": model.get("oos_corr_range"), "oos_r2": model.get("oos_r2_log_range"),
                   "naive_r2": model.get("naive_r2_log_range"), "band_hit": model.get("oos_share_inside_10_90_band"),
                   "oos_days": model.get("oos_n")},
    }
    if opex:
        h = (research.get("hypotheses") or {}).get("opex_day") or {}
        out["opex_note"] = {"mean_bp": h.get("mean_bp"), "up_share": h.get("up_share"), "n": h.get("n")}
    return out


# ---------------------------------------------------------------------------
# Model 2: weekly regime
# ---------------------------------------------------------------------------
WEEKLY_LABELS = {
    "nfci_chg": ("Financial conditions (Chicago Fed), weekly change", "tightening"),
    "real10_chg5": ("10-year real yield, 1-week change (bp)", "rising"),
    "term_premium_chg5": ("10-year term premium, 1-week change (bp)", "rising"),
    "tnx_chg5": ("10-year yield, 1-week change (bp)", "rising"),
    "dxy_r5": ("Dollar index, 1-week change", "rising"),
    "claims_4wk_chg": ("Jobless claims, 4-week trend", "rising"),
    "baa_spread_chg5": ("Corporate credit spread, 1-week change (bp)", "widening"),
    "oil_r5": ("Crude oil, 1-week change", "rising"),
    "copper_gold_chg5": ("Copper vs gold, 1-week change", "rising"),
    "qqq_r5": ("QQQ, last 5 days", "rising"),
}


def weekly_regime(close, fred, day, research):
    """Fixed-direction regime score (research: weekly_regime_score). Positive = tailwind for NQ."""
    model = (research or {}).get("models", {}).get("weekly_regime_score")
    if not model or "production" not in model:
        return None
    prod = model["production"]

    def fs(sid):
        return fred[sid].dropna() if fred is not None and sid in fred.columns else pd.Series(dtype="float64")

    def c(sym):
        return before(close[sym], day) if sym in close.columns else pd.Series(dtype="float64")

    def diff_n(s, n, scale=1.0):
        return (s.iloc[-1] - s.iloc[-1 - n]) * scale if len(s) > n else None

    def pct_n(s, n):
        return s.iloc[-1] / s.iloc[-1 - n] - 1 if len(s) > n else None

    nfci, icsa = fs("NFCI"), fs("ICSA")
    claims = None
    if len(icsa) >= 8:
        avg = icsa.rolling(4).mean().dropna()
        claims = avg.iloc[-1] / avg.iloc[-5] - 1 if len(avg) >= 5 else None
    raw = {
        "nfci_chg": diff_n(nfci, 1),
        "real10_chg5": diff_n(fs("DFII10"), 5, 100),
        "term_premium_chg5": diff_n(fs("THREEFYTP10"), 5, 100),
        "dxy_r5": pct_n(c("DX-Y.NYB"), 5),
        "baa_spread_chg5": diff_n(fs("BAA10Y"), 5, 100),
        "claims_4wk_chg": claims,
        "oil_r5": pct_n(c("CL=F"), 5),
    }
    parts, missing, vals = [], [], []
    for k in prod["features"]:
        v = raw.get(k)
        if v is None or (isinstance(v, float) and math.isnan(v)):
            missing.append(k)
            continue
        z = max(-3.0, min(3.0, (v - prod["mean"][k]) / (prod["std"][k] or 1)))
        effect = prod["signs"][k] * z
        vals.append(effect)
        name, _ = WEEKLY_LABELS.get(k, (k, "rising"))
        pct_like = k in ("dxy_r5", "oil_r5", "claims_4wk_chg")
        parts.append({"key": k, "name": name, "value": r(v * 100 if pct_like else v, 3 if k == "nfci_chg" else 2),
                      "unit": "%" if pct_like else ("" if k == "nfci_chg" else " bp"), "z": r(z, 2), "effect": r(effect, 2)})
    if len(vals) < 4:
        return {"label": None, "missing": missing, "drivers": parts}
    score = float(np.mean(vals))
    lo, hi = prod["cutoffs"]
    terc = {t["name"]: t for t in model.get("terciles", [])}
    if score <= lo:
        bucket, label = "weakest third", "Headwind"
    elif score <= hi:
        bucket, label = "middle third", "Mixed"
    else:
        bucket, label = "strongest third", "Tailwind"
    parts.sort(key=lambda p: -abs(p["effect"] or 0))
    return {
        "label": label, "bucket": bucket, "score": r(score, 2), "cutoffs": [r(lo, 2), r(hi, 2)],
        "history": terc.get(bucket), "terciles": model.get("terciles"),
        "drivers": parts, "missing": missing,
        "nfci_level": r(nfci.iloc[-1], 3) if len(nfci) else None,
        "nfci_as_of": str(nfci.index[-1].date()) if len(nfci) else None,
        "record": {"ic": model.get("ic"), "ic_t": model.get("ic_t"), "weeks": model.get("n")},
    }


# ---------------------------------------------------------------------------
# Context panels
# ---------------------------------------------------------------------------
def liquidity_panel(fred):
    if fred is None:
        return None

    def fs(sid):
        return fred[sid].dropna() if sid in fred.columns else pd.Series(dtype="float64")

    rows = []
    walcl, res, tga, rrp = to_bn(fs("WALCL")), to_bn(fs("WRESBAL")), to_bn(fs("WTREGEN")), to_bn(fs("RRPONTSYD"))

    def weekly_row(name, s, good, sign):
        if len(s) < 5:
            return
        rows.append({"name": name, "value": r(s.iloc[-1], 0), "unit": "$bn", "change": r(s.iloc[-1] - s.iloc[-5], 0),
                     "change_label": "4-week change", "as_of": str(s.index[-1].date()), "good": good, "good_sign": sign})

    weekly_row("Fed total assets", walcl, "Good for NQ when rising", 1)
    weekly_row("Bank reserves at the Fed", res, "Good for NQ when rising", 1)
    weekly_row("Treasury cash (TGA)", tga, "Good for NQ when falling", -1)
    if len(rrp) > 20:
        rows.append({"name": "Overnight reverse repo", "value": r(rrp.iloc[-1], 0), "unit": "$bn",
                     "change": r(rrp.iloc[-1] - rrp.iloc[-21], 0), "change_label": "1-month change",
                     "as_of": str(rrp.index[-1].date()), "good": "Good for NQ when falling", "good_sign": -1})
    if len(walcl) >= 5 and len(tga) >= 5:
        df = pd.DataFrame({"walcl": walcl, "tga": tga.reindex(walcl.index, method="ffill")})
        df["rrp"] = rrp.reindex(df.index, method="ffill") if len(rrp) else 0.0
        net = (df["walcl"] - df["tga"] - df["rrp"].fillna(0)).dropna()
        if len(net) >= 5:
            rows.append({"name": "Net liquidity (assets minus TGA minus repo)", "value": r(net.iloc[-1], 0), "unit": "$bn",
                         "change": r(net.iloc[-1] - net.iloc[-5], 0), "change_label": "4-week change",
                         "as_of": str(net.index[-1].date()), "good": "Good for NQ when rising", "good_sign": 1})
    sofr, iorb = fs("SOFR"), fs("IORB")
    if len(sofr) and len(iorb):
        spread = (sofr - iorb.reindex(sofr.index, method="ffill")).dropna() * 100
        if len(spread):
            rows.append({"name": "SOFR minus interest on reserves", "value": r(spread.iloc[-1], 0), "unit": "bp",
                         "change": None, "as_of": str(spread.index[-1].date()), "good_sign": -1,
                         "good": "Above zero means banks are paying up for cash (funding strain)"})
    conds = []
    for sid, name, unit, sign, good in (
        ("NFCI", "Chicago Fed financial conditions", "", -1, "Below zero = looser than average. Tightening was the best weekly warning in the backtest"),
        ("STLFSI4", "St. Louis Fed stress index", "", -1, "Zero = normal stress"),
        ("BAA10Y", "Baa corporate spread over 10Y", "%", -1, "Good for NQ when narrowing"),
        ("T10YIE", "10-year breakeven inflation", "%", -1, "Rising = more inflation priced"),
        ("THREEFYTP10", "10-year term premium", "%", -1, "Rising = bond buyers want more pay (deficits, supply)"),
        ("T10Y3M", "10Y minus 3M", "%", 0, "Curve shape"),
    ):
        s = fs(sid)
        if len(s) < 2:
            continue
        n = 1 if sid in ("NFCI", "STLFSI4") else min(5, len(s) - 1)
        chg = (s.iloc[-1] - s.iloc[-1 - n]) * (1 if unit == "" else 100)
        conds.append({"name": name, "value": r(s.iloc[-1], 3 if unit == "" else 2), "unit": unit,
                      "change": r(chg, 3 if unit == "" else 0), "change_unit": "" if unit == "" else "bp",
                      "change_label": "1-week change", "as_of": str(s.index[-1].date()), "good": good,
                      "good_sign": sign})
    return {"plumbing": rows, "conditions": conds}


def global_panel(close, day):
    rows = []
    for sym, name, group in config.GLOBAL_MARKETS:
        if sym not in close.columns:
            continue
        s = close[sym].dropna()
        s = s[s.index <= pd.Timestamp(day)]
        if len(s) < 2:
            continue
        rows.append({"symbol": sym, "name": name, "group": group, "last": r(s.iloc[-1], 4 if "=X" in sym else 2),
                     "change": r((s.iloc[-1] / s.iloc[-2] - 1) * 100), "as_of": str(s.index[-1].date()),
                     "today": s.index[-1] == pd.Timestamp(day)})
    return rows


def positioning_panel(raw):
    path = raw / "cftc.json"
    if not path.exists():
        return None
    try:
        df = pd.DataFrame(json.loads(path.read_text()))
        if df.empty:
            return None
        df["date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"]).dt.tz_localize(None)
        df = df.sort_values("date").set_index("date")
        num = lambda c: pd.to_numeric(df[c], errors="coerce")  # noqa: E731
        oi = num("open_interest_all")
        out = {"as_of": str(df.index[-1].date()), "open_interest": int(oi.iloc[-1]), "groups": []}
        for key, name, lc, sc in (("lev", "Leveraged funds (hedge funds, CTAs)", "lev_money_positions_long", "lev_money_positions_short"),
                                  ("am", "Asset managers (pensions, mutual funds)", "asset_mgr_positions_long", "asset_mgr_positions_short"),
                                  ("dealer", "Dealers (banks)", "dealer_positions_long_all", "dealer_positions_short_all")):
            net = num(lc) - num(sc)
            pct = net / oi * 100
            win = pct.iloc[-156:]
            z = (pct.iloc[-1] - win.mean()) / win.std() if len(win) > 20 and win.std() > 0 else None
            out["groups"].append({"key": key, "name": name, "net": int(net.iloc[-1]), "net_pct_oi": r(pct.iloc[-1], 1),
                                  "week_change": int(net.iloc[-1] - net.iloc[-2]) if len(net) > 1 else None,
                                  "z_3y": r(z, 2)})
        return out
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Positioning panel failed ({exc})")
        return None


def sentiment_panel(raw, research):
    path = raw / "fear_greed.json"
    if not path.exists():
        return None
    try:
        fg = json.loads(path.read_text())
        if fg.get("score") is None:
            return None
        table = ((research or {}).get("tables") or {}).get("daily_by_fear_greed")
        return {"score": r(fg.get("score"), 0), "rating": fg.get("rating"),
                "previous_close": r(fg.get("previous_close"), 0), "previous_week": r(fg.get("previous_1_week"), 0),
                "previous_month": r(fg.get("previous_1_month"), 0), "as_of": fg.get("timestamp"),
                "history": table}
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Sentiment panel failed ({exc})")
        return None


def research_record(research):
    if not research:
        return None
    m = research.get("models", {})
    comp = m.get("daily_direction_engine_composite", {})
    daily_ml = m.get("daily_direction_selected_features", {})
    hyp = research.get("hypotheses", {})
    return {
        "sample": research.get("sample"), "generated_at_utc": research.get("generated_at_utc"),
        "daily_score_hit": comp.get("hit_rate"), "always_long_hit": comp.get("always_long_hit"),
        "daily_ml_hit": daily_ml.get("hit_rate"), "daily_ml_always_long": daily_ml.get("always_long_hit"),
        "opex_day": hyp.get("opex_day"), "fear_greed_low": hyp.get("fear_greed_25_or_below"),
        "rally_2y_up": hyp.get("rally_while_2y_yield_rises_next_day"),
        "nq_lagged_es": hyp.get("nq_lagged_es_prior_day"),
        "report_url": "https://github.com/kkgsoowoo/nq-bias/blob/main/research/REPORT.md",
    }


def build(raw, close, high, low, opens, day, nq):
    research = load_research()
    fred = load_fred(raw)
    out = {}
    for key, fn in (
        ("range_forecast", lambda: range_forecast(close, high, low, opens, day, nq, research)),
        ("weekly_regime", lambda: weekly_regime(close, fred, day, research)),
        ("liquidity", lambda: liquidity_panel(fred)),
        ("global", lambda: global_panel(close, day)),
        ("positioning", lambda: positioning_panel(raw)),
        ("sentiment", lambda: sentiment_panel(raw, research)),
        ("research", lambda: research_record(research)),
    ):
        try:
            out[key] = fn()
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {key} failed ({exc})")
            out[key] = None
    return out


# ---------------------------------------------------------------------------
# UNPRICED's lens: the things he checks, with today's numbers and his reasoning
# ---------------------------------------------------------------------------
def publish_unpriced(out_dir):
    """Copy his reads and the reasoning playbook to the website for the morning thesis."""
    reads, playbook, notes = (ROOT / "reads" / f for f in ("unpriced.json", "playbook.json", "notes.json"))
    data = {"playbook": json.loads(playbook.read_text()) if playbook.exists() else None,
            "notes": json.loads(notes.read_text()) if notes.exists() else None,
            "reads": json.loads(reads.read_text()) if reads.exists() else []}
    (out_dir / "unpriced.json").write_text(json.dumps(data, indent=1))


def unpriced_lens(close, today, extra, events, day):
    def c(sym):
        return before(close[sym], day) if sym in close.columns else pd.Series(dtype="float64")

    def ch(sym, n=1):
        s = c(sym)
        return (s.iloc[-1] / s.iloc[-1 - n] - 1) * 100 if len(s) > n else None

    rates = {x["id"]: x for x in (today.get("rates") or [])}
    items = []

    def nice(text):
        """2026-12-03 -> Dec 3"""
        import re  # noqa: PLC0415
        return re.sub(r"(\d{4})-(\d{2})-(\d{2})",
                      lambda m: date(int(m[1]), int(m[2]), int(m[3])).strftime("%b ") + str(int(m[3])), text)

    def add(key, title, state, evidence, logic, read):
        logic = logic if logic.endswith(".") else logic + "."
        items.append({"key": key, "title": title, "state": state, "evidence": nice(evidence), "logic": logic, "read": read})

    y10 = rates.get("DGS10")
    if y10 and y10.get("value") is not None:
        v = y10["value"]
        add("ten_year", "The 10-year against his 5% line", "bearish" if v >= 5 else "watch" if v >= 4.85 else "neutral",
            f"10-year {v:.2f}% ({y10['as_of']})",
            "He treats 5% on the 10-year as the key threshold; above it, long-duration tech carries the most pressure.", "Nov 30")
    real = rates.get("DFII10")
    if real and real.get("value") is not None:
        v = real["value"]
        add("real_yield", "Real yields", "bearish" if v >= 2.7 else "watch" if v >= 2.4 else "neutral",
            f"10-year real yield {v:.2f}%, {real.get('change_bp', 0):+.0f} bp on the day ({real['as_of']})",
            "A real yield around 2.7% and up is the valuation pressure he cites for NQ over ES.", "Nov 30, Dec 1")

    q1, spy1, zt1, zn1 = ch("QQQ"), ch("SPY"), ch("ZT=F"), ch("ZN=F")
    if q1 is not None and zt1 is not None and zn1 is not None:
        if q1 > 0.3 and zt1 < 0:
            st, ev, lg = "bearish", f"QQQ {q1:+.2f}% while 2-year note futures fell {zt1:+.2f}% (2-year yield up)", "A rally while the 2-year yield rises is fragile and tends to fade."
        elif q1 < -0.3 and zn1 > 0:
            st, ev, lg = "bearish", f"QQQ {q1:+.2f}% while 10-year note futures rose {zn1:+.2f}% (yields down)", "Yields falling while stocks fall is defensive positioning, not bullish rates relief."
        elif q1 > 0.3 and zt1 > 0:
            st, ev, lg = "bullish", f"QQQ {q1:+.2f}% with 2-year note futures up {zt1:+.2f}% (yields easing)", "A rally with rates relief behind it is the healthier kind."
        else:
            st, ev, lg = "neutral", f"QQQ {q1:+.2f}%, 2-year note futures {zt1:+.2f}%", "No clear stocks-versus-rates tell on the last session."
        add("rates_vs_stocks", "Stocks versus the 2-year", st, ev, lg, "Nov 23, Nov 25")

    rsp1, iwm1 = ch("RSP"), ch("IWM")
    if q1 is not None and spy1 is not None and rsp1 is not None and iwm1 is not None:
        lag_es = q1 - spy1
        if q1 > 0 and (q1 - rsp1 > 0.5 and q1 - iwm1 > 0.5):
            st, lg = "bearish", "QQQ up while equal-weight and small caps lag is a narrow, cap-weighted rally he distrusts."
        elif lag_es < -0.3:
            st, lg = "bearish", "NQ lagging ES (or the Dow) is a leadership warning: money is leaving tech first."
        elif lag_es > 0.3 and rsp1 > 0 and iwm1 > 0:
            st, lg = "bullish", "Tech leading with broad participation behind it."
        else:
            st, lg = "neutral", "No strong leadership signal."
        add("leadership", "Leadership and breadth of the rally", st,
            f"QQQ {q1:+.2f}%, SPY {spy1:+.2f}%, RSP {rsp1:+.2f}%, IWM {iwm1:+.2f}%", lg, "Dec 2, Dec 3")

    smh1, smh5, q5 = ch("SMH"), ch("SMH", 5), ch("QQQ", 5)
    if smh1 is not None and q1 is not None:
        rel = smh1 - q1
        st = "bearish" if rel < -0.5 or (smh5 is not None and q5 is not None and smh5 - q5 < -2) else "bullish" if rel > 0.5 else "neutral"
        add("semis", "Semis, NQ's engine", st,
            f"SMH {smh1:+.2f}% vs QQQ {q1:+.2f}% on the day; {smh5:+.2f}% vs {q5:+.2f}% over 5 days" if smh5 is not None else f"SMH {smh1:+.2f}%",
            "Semis lead NQ; semis momentum fading is his early reversal tell.", "Nov 30, Dec 3")

    br, vol = today.get("breadth") or {}, today.get("volume") or {}
    if br.get("total"):
        up, dn = br["up"], br["down"]
        heavy_dn, heavy_up = vol.get("ndx_heavy_down", 0), vol.get("ndx_heavy_up", 0)
        st = "bearish" if dn > up and heavy_dn > heavy_up else "bullish" if up > dn and heavy_up > heavy_dn else "neutral"
        add("breadth_volume", "Breadth with volume", st,
            f"Nasdaq-100 {up} up, {dn} down; heavy-volume names {heavy_up} up, {heavy_dn} down",
            "Breadth only counts when volume backs it; holiday-volume rallies count for less.", "Nov 30")

    hy = rates.get("BAMLH0A0HYM2")
    if hy and hy.get("value") is not None:
        d = hy.get("change_bp") or 0
        st = "bearish" if d >= 5 else "bullish" if d <= -5 else "neutral"
        add("credit", "Credit and AI financing", st, f"High-yield spread {hy['value']:.2f}%, {d:+.0f} bp on the day ({hy['as_of']})",
            "Credit is his system check: widening spreads or stress in AI-linked borrowers threaten AI capex.", "Nov 23, Nov 25")

    fed = (events or {}).get("fed") or {}
    if fed.get("odds_pct") is not None:
        hike = "hike" in str(fed.get("expectation", "")).lower()
        st = "bearish" if hike and fed["odds_pct"] >= 70 else "neutral"
        add("fed", "The Fed path", st, f"Next FOMC {fed.get('next_meeting')}: {fed.get('expectation')} at {fed['odds_pct']}% ({fed.get('as_of')})",
            "With a hike all but certain, the risk he flags is hawkish guidance for 2027, not the hike itself.", "Nov 25, Dec 2")

    liq = (extra.get("liquidity") or {}).get("plumbing") or []
    res = next((x for x in liq if x["name"].startswith("Bank reserves")), None)
    if res and res.get("change") is not None:
        add("liquidity", "Liquidity", "bearish" if res["change"] < 0 else "bullish" if res["change"] > 0 else "neutral",
            f"Bank reserves ${res['value']:,.0f}bn, {'down' if res['change'] < 0 else 'up'} ${abs(res['change']):,.0f}bn over 4 weeks",
            "He counts contracting reserves (and a strong dollar) as a liquidity headwind.", "Nov 30")

    dxy5 = ch("DX-Y.NYB", 5)
    if dxy5 is not None:
        add("dollar", "The dollar", "bearish" if dxy5 > 0.5 else "bullish" if dxy5 < -0.5 else "neutral",
            f"Dollar index {dxy5:+.2f}% over 5 days", "A strong dollar tightens global conditions and weighs on NQ.", "Nov 23, Nov 30")

    g = {x["symbol"]: x for x in (extra.get("global") or [])}
    asia = [g[s]["change"] for s in ("^KS11", "^TWII") if s in g and g[s].get("change") is not None]
    if asia:
        a = float(np.mean(asia))
        when = "today" if any(g[s].get("today") for s in ("^KS11", "^TWII") if s in g) else "last session"
        add("asia", "Asia's chip markets", "bearish" if a < -1 else "bullish" if a > 1 else "neutral",
            f"Korea and Taiwan average {a:+.2f}% ({when})",
            "Korea and Taiwan are the chip supply chain; a split or a selloff there is part of his overnight read.", "Nov 23")

    se = extra.get("sentiment") or {}
    if se.get("score") is not None:
        s = se["score"]
        add("sentiment", "Sentiment and squeeze risk", "watch" if s <= 25 or s >= 75 else "neutral",
            f"Fear & Greed {s:.0f} ({se.get('rating')})",
            "Extreme fear (around 20) means squeeze risk for shorts even in a bearish regime; extreme greed means complacency.", "Nov 20")

    evs = [e for e in (events or {}).get("events", []) if e.get("date") == day.isoformat()]
    flows = [e for e in evs if e.get("kind") in ("flows", "market")]
    opex = day == third_friday(day.year, day.month)
    flow_bits = [e["name"] for e in flows] + (["Monthly options expiration"] if opex and not any("expiration" in e["name"].lower() for e in flows) else [])
    if is_month_end(day):
        flow_bits.append("Month-end rebalancing window")
    if flow_bits:
        add("flows", "Flows and the calendar", "watch", "; ".join(flow_bits),
            "He plans around options expiry and month-end rebalancing, and discounts moves when the bond market is shut.", "Nov 11, Nov 20, Nov 30")
    rank = {"high": 0, "medium": 1, "low": 2, "info": 3}
    cats = sorted([e for e in evs if e.get("kind") in ("data", "fed", "bonds", "earnings", "global")],
                  key=lambda e: (rank.get(e.get("impact"), 9), e.get("time_et")))
    if cats:
        top = cats[0]
        add("catalyst", "Today's main catalyst" if top.get("impact") in ("high", "medium") else "On today's calendar", "watch", f"{top['name']} at {top['time_et']} New York",
            top.get("why") or "Name the one release that matters and what hot and cool prints would do.", None)

    tally = {k: sum(1 for i in items if i["state"] == k) for k in ("bearish", "bullish", "neutral", "watch")}
    lean = "bearish" if tally["bearish"] >= tally["bullish"] + 3 else "bullish" if tally["bullish"] >= tally["bearish"] + 3 else "mixed"
    return {"items": items, "tally": tally, "lean": lean, "session_date": day.isoformat()}
