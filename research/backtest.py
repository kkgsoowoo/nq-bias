"""
Research: which macro, liquidity, global and positioning indicators actually help an NQ read?

Runs on GitHub Actions (it needs internet and the FRED key):

    python research/backtest.py

For every trading day since 2008 it builds what was knowable BEFORE the 9:30 AM New York open
(US closes from the day before, Asia's close that morning, Europe's open, FRED data only after it
was published, CFTC positioning only after the Friday release), then measures how well each
indicator lined up with:

  d1   QQQ open -> close that day           (daily direction: the NQ cash session)
  rng  QQQ (high - low) / open that day     (movement risk: how big the day is)
  w1   QQQ Monday open -> Friday close       (weekly direction, one sample per week)

It also fits walk-forward models (refit every quarter, tested only on later data) so the
results are out of sample. Output: research/results.json and research/REPORT.md.
"""
import json
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
START = "2007-06-01"

YAHOO = [
    # US equities and breadth
    "QQQ", "SPY", "RSP", "IWM", "IWF", "IWD", "SMH", "QQEW", "NVDA", "AVGO", "AMD", "MU", "TSM",
    # volatility
    "^VIX", "^VIX3M", "^VXN", "^MOVE",
    # rates
    "^TNX", "^FVX", "^TYX", "^IRX", "ZN=F", "ZT=F",
    # credit
    "HYG", "LQD", "IEF", "TLT",
    # FX and commodities
    "DX-Y.NYB", "JPY=X", "CNY=X", "EURUSD=X", "CL=F", "GC=F", "HG=F", "BTC-USD",
    # global equities: Asia closes before the US open; Europe's open is known before it
    "^N225", "^KS11", "^TWII", "^HSI", "000001.SS", "^GDAXI", "^STOXX50E", "^FTSE",
]
ASIA = {"^N225": "nikkei", "^KS11": "kospi", "^TWII": "taiex", "^HSI": "hang_seng", "000001.SS": "shanghai"}
EUROPE = {"^GDAXI": "dax", "^STOXX50E": "stoxx50", "^FTSE": "ftse"}

# FRED series and how many business days after the observation date they are public before the open
# (daily rates: posted the next business day in the afternoon -> usable 2 business days later)
FRED = {
    "WALCL": 2, "WTREGEN": 2, "WRESBAL": 2,           # Fed balance sheet, Treasury cash, reserves (Wed, out Thu 4:30 PM)
    "RRPONTSYD": 2, "SOFR": 2, "IORB": 2, "IOER": 2, "EFFR": 2,
    "T10YIE": 2, "T5YIFR": 2, "THREEFYTP10": 2, "DFII10": 2, "DGS2": 2, "DGS10": 2, "T10Y3M": 2,
    "BAA10Y": 2, "AAA10Y": 2, "BAMLH0A0HYM2": 2,
    "NFCI": 3, "STLFSI4": 5, "ICSA": 4,               # NFCI out Wed 8:30 AM, ICSA out Thu 8:30 AM
}
CFTC_DATASETS = ["gpe5-46if", "yw9f-hn96"]   # Traders in Financial Futures: futures only, combined
CFTC_NQ_CODES = ["209742", "209741", "20974+"]


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def load_yahoo():
    import yfinance as yf
    df = yf.download(YAHOO, start=START, interval="1d", auto_adjust=True, group_by="column",
                     multi_level_index=True, progress=False, threads=True)
    out = {}
    for field in ("Open", "High", "Low", "Close"):
        t = df[field].copy()
        t.index = pd.to_datetime(t.index).tz_localize(None).normalize()
        out[field] = t
    missing = [s for s in YAHOO if s not in out["Close"].columns or out["Close"][s].dropna().empty]
    print("Yahoo missing:", missing)
    return out, missing


def load_fred():
    import requests
    key = os.environ.get("FRED_API_KEY", "").strip()
    series, missing = {}, []
    if not key:
        print("No FRED_API_KEY; skipping FRED")
        return series, list(FRED)
    for sid in FRED:
        try:
            r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                             params={"series_id": sid, "api_key": key, "file_type": "json",
                                     "observation_start": "2003-01-01"}, timeout=30)
            r.raise_for_status()
            obs = r.json().get("observations", [])
            s = pd.Series({pd.Timestamp(o["date"]): float(o["value"]) for o in obs
                           if o["value"] not in (".", "")}, dtype="float64").sort_index()
            if s.empty:
                missing.append(sid)
                continue
            series[sid] = s
            print(f"FRED {sid}: {len(s)} obs, last {s.index[-1].date()}")
        except Exception as exc:  # noqa: BLE001
            print(f"FRED {sid} failed: {exc}")
            missing.append(sid)
    return series, missing


def load_cftc():
    """Nasdaq-100 E-mini positioning from the CFTC's Traders in Financial Futures report."""
    import requests
    for ds in CFTC_DATASETS:
        for code in CFTC_NQ_CODES:
            try:
                r = requests.get(f"https://publicreporting.cftc.gov/resource/{ds}.json",
                                 params={"$where": f"cftc_contract_market_code='{code}'",
                                         "$limit": 5000, "$order": "report_date_as_yyyy_mm_dd"},
                                 timeout=60)
                r.raise_for_status()
                rows = r.json()
                if not rows:
                    continue
                df = pd.DataFrame(rows)
                print(f"CFTC {ds} code {code}: {len(df)} rows; market {df.get('market_and_exchange_names', pd.Series(['?'])).iloc[-1]}")
                print("CFTC columns:", sorted(df.columns)[:80])
                return df, ds, code
            except Exception as exc:  # noqa: BLE001
                print(f"CFTC {ds}/{code} failed: {exc}")
    return None, None, None


def load_fear_greed():
    import requests
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/124 Safari/537.36",
               "Accept": "application/json, text/plain, */*"}
    base = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
    for url in (f"{base}/2021-01-01", f"{base}/2023-01-01", base):
        try:
            r = requests.get(url, headers=headers, timeout=30)
            r.raise_for_status()
            pts = r.json()["fear_and_greed_historical"]["data"]
            s = pd.Series({pd.Timestamp(datetime.fromtimestamp(p["x"] / 1000, tz=timezone.utc).date()): float(p["y"])
                           for p in pts}).sort_index()
            print(f"Fear & Greed: {len(s)} days from {s.index[0].date()} ({url})")
            return s
        except Exception as exc:  # noqa: BLE001
            print(f"Fear & Greed failed for {url}: {exc}")
    return None


# ---------------------------------------------------------------------------
# Alignment helpers: value usable on trading day t only once it was public
# ---------------------------------------------------------------------------
def asof(series, days, lag_bdays, tolerance=None):
    """For each trading day, the latest value whose (date + lag_bdays business days) <= that day."""
    s = series.dropna()
    if s.empty:
        return pd.Series(np.nan, index=days)
    left = pd.DataFrame({"t": pd.DatetimeIndex(days).astype("datetime64[ns]")})
    avail = s.index if lag_bdays == 0 else pd.DatetimeIndex([d + pd.offsets.BDay(lag_bdays) for d in s.index])
    right = pd.DataFrame({"t": pd.DatetimeIndex(avail).astype("datetime64[ns]"), "v": s.values}).sort_values("t")
    kw = {"tolerance": pd.Timedelta(days=tolerance)} if tolerance is not None else {}
    m = pd.merge_asof(left, right, on="t", direction="backward", **kw)
    return pd.Series(m["v"].values, index=days)


def prior(series, days):
    """US-close data: on day t use the latest value dated on an earlier business day."""
    return asof(series, days, 1)


def zscore(x, win=252, minp=126):
    m = x.rolling(win, min_periods=minp).mean()
    sd = x.rolling(win, min_periods=minp).std()
    return (x - m) / sd.replace(0, np.nan)


def third_friday(y, m):
    d = date(y, m, 15)
    return d + timedelta(days=(4 - d.weekday()) % 7)


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------
def build(yh, fred, cftc, fg):
    C, O, H, L = yh["Close"], yh["Open"], yh["High"], yh["Low"]
    q = C["QQQ"].dropna()
    days = q.index[q.index >= pd.Timestamp("2008-01-01")]
    days = pd.DatetimeIndex(days)

    def col(sym, field=C):
        return field[sym].dropna() if sym in field.columns else pd.Series(dtype="float64")

    def r(sym, n=1):
        s = col(sym)
        return s.pct_change(n, fill_method=None)

    F = pd.DataFrame(index=days)
    # targets
    F["d1"] = (C["QQQ"] / O["QQQ"] - 1).reindex(days)
    F["rng"] = ((H["QQQ"] - L["QQQ"]) / O["QQQ"]).reindex(days)
    F["cc1"] = q.pct_change(fill_method=None).reindex(days)

    # --- known at the open on day t ---
    F["qqq_gap"] = (O["QQQ"] / C["QQQ"].shift(1) - 1).reindex(days)
    F["abs_gap"] = F["qqq_gap"].abs()
    for sym, name in ASIA.items():
        s = r(sym)
        F[f"{name}_r"] = asof(s, days, 0, tolerance=0).fillna(0.0)
    F["asia_avg_r"] = F[[f"{n}_r" for n in ASIA.values()]].mean(axis=1)
    for sym, name in EUROPE.items():
        if sym in O.columns:
            g = (O[sym] / C[sym].shift(1) - 1).dropna()
            F[f"{name}_gap"] = asof(g, days, 0, tolerance=0).fillna(0.0)

    # --- US closes from the prior day ---
    F["qqq_r1"] = prior(r("QQQ"), days)
    F["qqq_r5"] = prior(r("QQQ", 5), days)
    F["qqq_ma50_gap"] = prior(q / q.rolling(50).mean() - 1, days)
    F["qqq_ma200_gap"] = prior(q / q.rolling(200).mean() - 1, days)
    F["qqq_spy_rel1"] = prior(r("QQQ") - r("SPY"), days)
    F["qqq_rsp_rel5"] = prior(r("QQQ", 5) - r("RSP", 5), days)
    F["qqq_iwm_rel5"] = prior(r("QQQ", 5) - r("IWM", 5), days)
    F["smh_qqq_rel1"] = prior(r("SMH") - r("QQQ"), days)
    F["smh_qqq_rel5"] = prior(r("SMH", 5) - r("QQQ", 5), days)
    F["qqew_qqq_rel1"] = prior(r("QQEW") - r("QQQ"), days)
    F["growth_value_rel5"] = prior(r("IWF", 5) - r("IWD", 5), days)
    rngq = ((H["QQQ"] - L["QQQ"]) / O["QQQ"]).dropna()
    F["rng_prev"] = prior(rngq, days)
    F["rng_avg5"] = prior(rngq.rolling(5).mean(), days)
    F["rng_avg20"] = prior(rngq.rolling(20).mean(), days)
    vix, vix3m, vxn, move = col("^VIX"), col("^VIX3M"), col("^VXN"), col("^MOVE")
    F["vix_lvl"] = prior(np.log(vix), days)
    F["vix_chg1"] = prior(np.log(vix).diff(), days)
    if not vix3m.empty:
        F["vix_ts"] = prior(vix / vix3m.reindex(vix.index), days)
    if not vxn.empty:
        F["vxn_vix"] = prior(vxn / vix.reindex(vxn.index), days)
    if not move.empty:
        F["move_lvl"] = prior(np.log(move), days)
        F["move_chg5"] = prior(np.log(move).diff(5), days)
    tnx = col("^TNX")
    F["tnx_lvl"] = prior(tnx, days)
    F["tnx_chg1"] = prior(tnx.diff() * 100, days)
    F["tnx_chg5"] = prior(tnx.diff(5) * 100, days)
    F["zt_r1"] = prior(r("ZT=F"), days)
    F["zn_r1"] = prior(r("ZN=F"), days)
    F["rally_2y_up"] = ((F["qqq_r1"] > 0) & (F["zt_r1"] < 0)).astype(float)
    F["dxy_r1"] = prior(r("DX-Y.NYB"), days)
    F["dxy_r5"] = prior(r("DX-Y.NYB", 5), days)
    F["usdjpy_r1"] = prior(r("JPY=X"), days)
    F["usdjpy_r5"] = prior(r("JPY=X", 5), days)
    F["usdcny_r5"] = prior(r("CNY=X", 5), days)
    F["oil_r1"] = prior(r("CL=F"), days)
    F["oil_r5"] = prior(r("CL=F", 5), days)
    F["gold_r1"] = prior(r("GC=F"), days)
    cu, au = col("HG=F"), col("GC=F")
    if not cu.empty and not au.empty:
        ratio = (cu / au.reindex(cu.index)).dropna()
        F["copper_gold_chg5"] = prior(np.log(ratio).diff(5), days)
    F["btc_r1"] = prior(r("BTC-USD"), days)
    F["hyg_ief_rel1"] = prior(r("HYG") - r("IEF"), days)
    F["hyg_ief_rel5"] = prior(r("HYG", 5) - r("IEF", 5), days)
    F["lqd_ief_rel5"] = prior(r("LQD", 5) - r("IEF", 5), days)
    F["composite"] = engine_composite(C, days)

    # --- FRED, only after publication ---
    def fr(sid):
        return asof(fred[sid], days, FRED[sid]) if sid in fred else pd.Series(np.nan, index=days)

    rrp = fr("RRPONTSYD").fillna(0.0)
    walcl, tga, res = fr("WALCL"), fr("WTREGEN"), fr("WRESBAL")
    netliq = walcl - tga - rrp * (1 if rrp.max() > 1e4 else 1000)   # WALCL and WTREGEN are $mn; RRP is $bn
    F["netliq_chg20"] = netliq.pct_change(20, fill_method=None)
    F["netliq_chg60"] = netliq.pct_change(60, fill_method=None)
    F["walcl_chg20"] = walcl.pct_change(20, fill_method=None)
    F["reserves_chg20"] = res.pct_change(20, fill_method=None)
    F["tga_chg20"] = tga.pct_change(20, fill_method=None)
    F["rrp_chg20"] = rrp.diff(20)
    pol = fr("IORB").combine_first(fr("IOER"))
    F["sofr_minus_iorb"] = (fr("SOFR") - pol) * 100
    F["effr_minus_iorb"] = (fr("EFFR") - pol) * 100
    F["breakeven10_chg5"] = fr("T10YIE").diff(5) * 100
    F["fwd5y5y_chg5"] = fr("T5YIFR").diff(5) * 100
    F["term_premium_lvl"] = fr("THREEFYTP10")
    F["term_premium_chg5"] = fr("THREEFYTP10").diff(5) * 100
    F["real10_lvl"] = fr("DFII10")
    F["real10_chg5"] = fr("DFII10").diff(5) * 100
    F["curve_10y3m"] = fr("T10Y3M")
    F["baa_spread_chg5"] = fr("BAA10Y").diff(5) * 100
    F["hy_spread_chg5"] = fr("BAMLH0A0HYM2").diff(5) * 100
    F["nfci_lvl"] = fr("NFCI")
    F["nfci_chg"] = fr("NFCI").diff(5)
    F["stress_lvl"] = fr("STLFSI4")
    icsa = fred.get("ICSA")
    if icsa is not None:
        F["claims_4wk_chg"] = asof(icsa.rolling(4).mean().pct_change(4, fill_method=None), days, FRED["ICSA"])

    # --- CFTC positioning (as of Tuesday, out Friday afternoon -> usable Monday) ---
    if cftc is not None:
        pos = cftc_positions(cftc)
        for c in pos.columns:
            F[f"cftc_{c}"] = asof(pos[c], days, 4)   # Tuesday data, out Friday 3:30 PM -> Monday

    # --- Fear & Greed (prior day) ---
    if fg is not None:
        F["fear_greed"] = prior(fg, days)
        F["fear_greed_chg5"] = prior(fg.diff(5), days)

    # --- calendar ---
    dts = days.to_series()
    F["monday"] = (days.weekday == 0).astype(float)
    F["friday"] = (days.weekday == 4).astype(float)
    ym = pd.Series(days.year * 100 + days.month, index=days)
    pos_in_month = ym.groupby(ym).cumcount()
    left_in_month = ym.groupby(ym).cumcount(ascending=False)
    F["month_end"] = (left_in_month < 2).astype(float)
    F["month_start"] = (pos_in_month < 2).astype(float)
    opex = {pd.Timestamp(third_friday(y, m)) for y in range(2007, 2028) for m in range(1, 13)}
    F["opex_week"] = dts.apply(lambda d: float(any(0 <= (o - d).days <= 4 for o in opex if abs((o - d).days) < 7)))
    F["opex_day"] = dts.isin(opex).astype(float)
    return F


def engine_composite(C, days):
    """The site's composite score, rebuilt from prior-day closes (breadth uses QQEW vs QQQ)."""
    sys.path.insert(0, str(ROOT.parent / "engine"))
    import config  # noqa: PLC0415
    layer_scores = []
    for layer in config.LAYERS:
        zs = []
        for inp in layer["inputs"]:
            if inp["kind"] == "pct" and inp["symbol"] in C.columns:
                mv = C[inp["symbol"]].dropna().pct_change(fill_method=None)
            elif inp["kind"] == "spread" and inp["symbol"] in C.columns and inp["vs"] in C.columns:
                mv = C[inp["symbol"]].pct_change(fill_method=None) - C[inp["vs"]].pct_change(fill_method=None)
            elif inp["kind"] == "basket":
                syms = [s for s in inp["symbols"] if s in C.columns]
                mv = C[syms].pct_change(fill_method=None).mean(axis=1)
            elif inp["kind"] == "breadth" and "QQEW" in C.columns:
                mv = C["QQEW"].pct_change(fill_method=None) - C["QQQ"].pct_change(fill_method=None)
            else:
                continue
            mv = mv.dropna()
            sd = mv.rolling(config.LOOKBACK_DAYS, min_periods=config.MIN_HISTORY).std().shift(1)
            z = (mv / sd).clip(-config.Z_CLIP, config.Z_CLIP) * inp["sign"]
            zs.append(z)
        if zs:
            layer_scores.append((pd.concat(zs, axis=1).mean(axis=1), layer["weight"]))
    num = sum(s * w for s, w in layer_scores)
    den = sum(w for _, w in layer_scores)
    return prior((num / den).dropna(), days)


def cftc_positions(df):
    def num(c):
        return pd.to_numeric(df[c], errors="coerce") if c in df.columns else None

    dcol = "report_date_as_yyyy_mm_dd"
    idx = pd.to_datetime(df[dcol]).dt.tz_localize(None).dt.normalize()
    oi = num("open_interest_all")
    out = {}
    pairs = {
        "lev": ("lev_money_positions_long", "lev_money_positions_short"),
        "am": ("asset_mgr_positions_long", "asset_mgr_positions_short"),
        "dealer": ("dealer_positions_long_all", "dealer_positions_short_all"),
    }
    for k, (lc, sc) in pairs.items():
        lo, sh = num(lc), num(sc)
        if lo is None or sh is None or oi is None:
            continue
        net = ((lo - sh) / oi).values
        s = pd.Series(net, index=idx).groupby(level=0).last().sort_index()
        out[f"{k}_net"] = s
        out[f"{k}_net_z"] = (s - s.rolling(156, min_periods=52).mean()) / s.rolling(156, min_periods=52).std()
        out[f"{k}_net_chg"] = s.diff()
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
PERIODS = [("2008-2012", "2008", "2012"), ("2013-2017", "2013", "2017"),
           ("2018-2021", "2018", "2021"), ("2022-2026", "2022", "2026")]
TARGETS = ["d1", "rng", "cc1"]
NOT_FEATURES = set(TARGETS) | {"w1"}


def spearman(x, y):
    m = x.notna() & y.notna()
    if m.sum() < 60:
        return np.nan, int(m.sum())
    return float(x[m].rank().corr(y[m].rank())), int(m.sum())


def quint_spread(x, y):
    m = x.notna() & y.notna()
    if m.sum() < 200:
        return np.nan, np.nan
    xs, ys = x[m], y[m]
    lo, hi = xs.quantile(0.2), xs.quantile(0.8)
    a, b = ys[xs >= hi], ys[xs <= lo]
    diff = a.mean() - b.mean()
    se = math.sqrt(a.var() / len(a) + b.var() / len(b))
    return float(diff), float(diff / se) if se > 0 else np.nan


def feature_table(F, W):
    feats = [c for c in F.columns if c not in NOT_FEATURES]
    out = []
    Z = F[feats].apply(zscore)
    for f in feats:
        x = Z[f]
        row = {"feature": f, "coverage_from": str(F[f].first_valid_index().date()) if F[f].notna().any() else None}
        for tgt in ("d1", "rng"):
            ic, n = spearman(x, F[tgt])
            row[f"{tgt}_ic"] = ic
            row[f"{tgt}_n"] = n
            row[f"{tgt}_t"] = ic * math.sqrt(n) if n and not np.isnan(ic) else np.nan
            per = []
            for name, a, b in PERIODS:
                sl = slice(a, b)
                pic, pn = spearman(x.loc[sl], F[tgt].loc[sl])
                per.append(pic)
            row[f"{tgt}_by_period"] = per
            same = [p for p in per if p is not None and not np.isnan(p)]
            row[f"{tgt}_same_sign"] = (sum(1 for p in same if np.sign(p) == np.sign(ic)) if same else 0)
        qs, qt = quint_spread(x, F["d1"])
        row["d1_top_minus_bottom_bp"] = qs * 1e4 if not np.isnan(qs) else np.nan
        row["d1_quint_t"] = qt
        wx = Z[f].reindex(W.index)
        ic, n = spearman(wx, W["w1"])
        row["w1_ic"], row["w1_n"] = ic, n
        row["w1_t"] = ic * math.sqrt(n) if n and not np.isnan(ic) else np.nan
        out.append(row)
    return pd.DataFrame(out), Z


def week_frame(F, C, O):
    q_open, q_close = O["QQQ"], C["QQQ"]
    wk = F.index.to_period("W-FRI")
    rows = {}
    for p, idx in pd.Series(F.index, index=F.index).groupby(wk):
        dts = idx.values
        if len(dts) < 3:
            continue
        a, b = pd.Timestamp(dts[0]), pd.Timestamp(dts[-1])
        rows[a] = q_close.get(b) / q_open.get(a) - 1
    return pd.DataFrame({"w1": pd.Series(rows)}).sort_index()


# ---------------------------------------------------------------------------
# Walk-forward models
# ---------------------------------------------------------------------------
def ridge_fit(X, y, alpha):
    Xa = np.column_stack([np.ones(len(X)), X])
    I = np.eye(Xa.shape[1])
    I[0, 0] = 0
    return np.linalg.solve(Xa.T @ Xa + alpha * I, Xa.T @ y)


def ridge_pred(beta, X):
    return np.column_stack([np.ones(len(X)), X]) @ beta


def walk_forward(Z, y, feats, alpha, start="2012-01-01", step=63, min_train=750, select=False):
    idx = Z.index
    preds = pd.Series(np.nan, index=idx)
    test_starts = [i for i in range(len(idx)) if idx[i] >= pd.Timestamp(start)][::step]
    chosen_log = []
    for s in test_starts:
        tr = slice(0, s)
        Xtr, ytr = Z[feats].iloc[tr].fillna(0.0), y.iloc[tr]
        ok = ytr.notna()
        if ok.sum() < min_train:
            continue
        use = feats
        if select:
            use = []
            for f in feats:
                ic, n = spearman(Z[f].iloc[tr], y.iloc[tr])
                if n > 500 and not np.isnan(ic) and abs(ic) * math.sqrt(n) > 2.5:
                    use.append(f)
            chosen_log.append((str(idx[s].date()), use))
            if not use:
                continue
        beta = ridge_fit(Z[use].iloc[tr].fillna(0.0).values[ok.values], ytr[ok].values, alpha)
        te = slice(s, min(s + step, len(idx)))
        preds.iloc[te] = ridge_pred(beta, Z[use].iloc[te].fillna(0.0).values)
    return preds, chosen_log


def direction_metrics(pred, y):
    m = pred.notna() & y.notna()
    p, t = pred[m], y[m]
    if len(p) < 100:
        return {}
    hit = float((np.sign(p) == np.sign(t)).mean())
    pnl = np.sign(p) * t
    by_year = {str(k): float((np.sign(g_p) == np.sign(t.loc[g_p.index])).mean())
               for k, g_p in p.groupby(p.index.year)}
    ic, n = spearman(p, t)
    conf = p.abs() >= p.abs().quantile(0.7)
    return {
        "n": int(len(p)), "hit_rate": hit, "ic": ic, "ic_t": ic * math.sqrt(n),
        "always_long_hit": float((t > 0).mean()),
        "strategy_sharpe": float(pnl.mean() / pnl.std() * math.sqrt(252)) if pnl.std() > 0 else None,
        "buy_hold_sharpe": float(t.mean() / t.std() * math.sqrt(252)),
        "hit_rate_top30pct_confidence": float((np.sign(p[conf]) == np.sign(t[conf])).mean()),
        "hit_by_year": by_year,
    }


RANGE_FEATS = ["vix_lvl", "rng_prev", "rng_avg5", "rng_avg20", "abs_gap", "vix_ts", "move_lvl", "vxn_vix",
               "monday", "friday", "opex_day", "month_end", "asia_abs"]


def range_model(F, start="2012-01-01", step=63):
    X = pd.DataFrame(index=F.index)
    for f in RANGE_FEATS:
        if f == "asia_abs":
            X[f] = F["asia_avg_r"].abs()
        elif f in ("rng_prev", "rng_avg5", "rng_avg20", "abs_gap"):
            X[f] = np.log(F[f] + 1e-4)
        elif f in F.columns:
            X[f] = F[f]
    X = X.dropna(axis=1, how="all")
    y = np.log(F["rng"] + 1e-4)
    feats = list(X.columns)
    pred = pd.Series(np.nan, index=F.index)
    idx = F.index
    starts = [i for i in range(len(idx)) if idx[i] >= pd.Timestamp(start)][::step]
    for s in starts:
        tr = X.iloc[:s].notna().all(axis=1) & y.iloc[:s].notna()
        if tr.sum() < 750:
            continue
        beta = ridge_fit(X.iloc[:s][tr].values, y.iloc[:s][tr].values, 1e-3)
        te = slice(s, min(s + step, len(idx)))
        Xt = X.iloc[te].copy()
        Xt = Xt.fillna(X.iloc[:s][tr].mean())
        pred.iloc[te] = ridge_pred(beta, Xt.values)
    m = pred.notna() & y.notna()
    naive = np.log(F["rng_avg20"] + 1e-4)
    mm = m & naive.notna()
    sse = ((y[mm] - pred[mm]) ** 2).sum()
    sse_naive = ((y[mm] - naive[mm]) ** 2).sum()
    sst = ((y[mm] - y[mm].mean()) ** 2).sum()
    # final fit on everything for production use
    ok = X.notna().all(axis=1) & y.notna()
    beta = ridge_fit(X[ok].values, y[ok].values, 1e-3)
    resid = y[ok] - ridge_pred(beta, X[ok].values)
    # in-sample interval check out of sample: share of days inside the 10-90% band
    lo_q, hi_q = float(resid.quantile(0.1)), float(resid.quantile(0.9))
    inside = ((y[mm] >= pred[mm] + lo_q) & (y[mm] <= pred[mm] + hi_q)).mean()
    corr = float(np.corrcoef(np.exp(pred[mm]), np.exp(y[mm]))[0, 1])
    return {
        "features": feats,
        "oos_n": int(mm.sum()),
        "oos_r2_log_range": float(1 - sse / sst),
        "naive_r2_log_range": float(1 - sse_naive / sst),
        "oos_corr_range": corr,
        "oos_share_inside_10_90_band": float(inside),
        "coef": dict(zip(["intercept"] + feats, map(float, beta))),
        "feature_means": {f: float(X[f][ok].mean()) for f in feats},
        "resid_q10": lo_q, "resid_q50": float(resid.quantile(0.5)), "resid_q90": hi_q,
    }


WEEKLY_FEATS = ["nfci_chg", "real10_chg5", "term_premium_chg5", "tnx_chg5", "dxy_r5", "claims_4wk_chg",
                 "baa_spread_chg5", "oil_r5", "copper_gold_chg5", "qqq_r5"]
# The regime score: directions fixed in advance from economics and UNPRICED's framework, not fitted.
# -1 = a rise is bad for NQ over the coming week.
REGIME_SIGNS = {"nfci_chg": -1, "real10_chg5": -1, "term_premium_chg5": -1, "dxy_r5": -1,
                "baa_spread_chg5": -1, "claims_4wk_chg": -1, "oil_r5": -1}


def weekly_model(F, W, start="2012-01-01", step=13, min_train=150, alpha=20.0):
    """A small weekly-regime model on a few economic inputs (raw values, standardized with training data)."""
    X = F[WEEKLY_FEATS].reindex(W.index)
    y = W["w1"]
    idx = X.index
    pred = pd.Series(np.nan, index=idx)
    starts = [i for i in range(len(idx)) if idx[i] >= pd.Timestamp(start)][::step]
    for s in starts:
        tr = X.iloc[:s]
        ok = tr.notna().all(axis=1) & y.iloc[:s].notna()
        if ok.sum() < min_train:
            continue
        mu, sd = tr[ok].mean(), tr[ok].std().replace(0, 1)
        beta = ridge_fit(((tr[ok] - mu) / sd).values, y.iloc[:s][ok].values, alpha)
        te = slice(s, min(s + step, len(idx)))
        pred.iloc[te] = ridge_pred(beta, ((X.iloc[te] - mu) / sd).fillna(0.0).values)
    m = direction_metrics(pred, y)
    mm = pred.notna() & y.notna()
    bull, bear = y[mm & (pred > 0)], y[mm & (pred <= 0)]
    lo, hi = pred[mm].quantile(1 / 3), pred[mm].quantile(2 / 3)
    m.update({
        "mean_week_when_model_up_pct": float(bull.mean() * 100), "up_share_when_model_up": float((bull > 0).mean()),
        "n_model_up": int(len(bull)),
        "mean_week_when_model_down_pct": float(bear.mean() * 100), "up_share_when_model_down": float((bear > 0).mean()),
        "n_model_down": int(len(bear)),
        "terciles": [{"name": n, "mean_week_pct": float(g.mean() * 100), "up_share": float((g > 0).mean()), "n": int(len(g))}
                     for n, g in (("weakest third", y[mm & (pred <= lo)]), ("middle third", y[mm & (pred > lo) & (pred <= hi)]),
                                  ("strongest third", y[mm & (pred > hi)]))],
        "cutoffs": [float(lo), float(hi)],
    })
    ok = X.notna().all(axis=1) & y.notna()
    mu, sd = X[ok].mean(), X[ok].std().replace(0, 1)
    beta = ridge_fit(((X[ok] - mu) / sd).values, y[ok].values, alpha)
    full_pred = pd.Series(ridge_pred(beta, ((X[ok] - mu) / sd).values), index=X[ok].index)
    m["production"] = {"features": WEEKLY_FEATS, "mean": {k: float(v) for k, v in mu.items()},
                       "std": {k: float(v) for k, v in sd.items()},
                       "coef": dict(zip(["intercept"] + WEEKLY_FEATS, map(float, beta))),
                       "cutoffs": [float(full_pred.quantile(1 / 3)), float(full_pred.quantile(2 / 3))]}
    return m


def regime_score(F, W, start="2012-01-01", min_train=150):
    """Equal-weight score: average of sign * z, with z from data before each week only."""
    feats = list(REGIME_SIGNS)
    X = F[feats].reindex(W.index)
    y = W["w1"]
    pred = pd.Series(np.nan, index=X.index)
    for i in range(len(X)):
        if X.index[i] < pd.Timestamp(start):
            continue
        hist = X.iloc[:i].dropna(how="all")
        if len(hist) < min_train:
            continue
        mu, sd = hist.mean(), hist.std().replace(0, np.nan)
        z = ((X.iloc[i] - mu) / sd).clip(-3, 3)
        vals = [REGIME_SIGNS[f] * z[f] for f in feats if not np.isnan(z[f])]
        if len(vals) >= 4:
            pred.iloc[i] = float(np.mean(vals))
    m = direction_metrics(pred, y)
    mm = pred.notna() & y.notna()
    lo, hi = pred[mm].quantile(1 / 3), pred[mm].quantile(2 / 3)
    m["terciles"] = [{"name": n, "mean_week_pct": float(g.mean() * 100), "up_share": float((g > 0).mean()), "n": int(len(g))}
                     for n, g in (("weakest third", y[mm & (pred <= lo)]), ("middle third", y[mm & (pred > lo) & (pred <= hi)]),
                                  ("strongest third", y[mm & (pred > hi)]))]
    m["cutoffs"] = [float(lo), float(hi)]
    per_feature = {}
    for f in feats:
        ic, n = spearman(REGIME_SIGNS[f] * X[f], y)
        per_feature[f] = {"ic_signed": ic, "n": n}
    m["per_feature"] = per_feature
    ok = X.notna().sum(axis=1) >= 4
    mu, sd = X[ok].mean(), X[ok].std()
    m["production"] = {"features": feats, "signs": REGIME_SIGNS,
                       "mean": {k: float(v) for k, v in mu.items()}, "std": {k: float(v) for k, v in sd.items()},
                       "cutoffs": [float(lo), float(hi)]}
    return m


def tercile_table(x, y):
    m = x.notna() & y.notna()
    xs, ys = x[m], y[m]
    if len(xs) < 90:
        return None
    lo, hi = xs.quantile(1 / 3), xs.quantile(2 / 3)
    rows = []
    for n, g in (("low", ys[xs <= lo]), ("middle", ys[(xs > lo) & (xs <= hi)]), ("high", ys[xs > hi])):
        rows.append({"bucket": n, "mean_pct": float(g.mean() * 100), "up_share": float((g > 0).mean()), "n": int(len(g))})
    return {"cutoffs": [float(lo), float(hi)], "rows": rows}


def hypotheses(F, W):
    """UNPRICED's rules of thumb, checked as simple conditional averages."""
    def cond(mask, tgt="d1"):
        y = F[tgt]
        a, b = y[mask & y.notna()], y[~mask & y.notna()]
        if len(a) < 30:
            return {"n": int(len(a))}
        diff = a.mean() - b.mean()
        se = math.sqrt(a.var() / len(a) + b.var() / len(b))
        return {"n": int(len(a)), "mean_bp": float(a.mean() * 1e4), "others_bp": float(b.mean() * 1e4),
                "diff_t": float(diff / se), "up_share": float((a > 0).mean())}

    out = {}
    out["rally_while_2y_yield_rises_next_day"] = cond(F["rally_2y_up"] == 1)
    out["nq_lagged_es_prior_day"] = cond(F["qqq_spy_rel1"] < -0.003)
    out["semis_lagged_qqq_prior_day"] = cond(F["smh_qqq_rel1"] < -0.005)
    if "fear_greed" in F:
        out["fear_greed_25_or_below"] = cond(F["fear_greed"] <= 25)
        out["fear_greed_75_or_above"] = cond(F["fear_greed"] >= 75)
    out["vix_backwardation"] = cond(F.get("vix_ts", pd.Series(0, index=F.index)) > 1)
    out["vix_backwardation_range"] = cond(F.get("vix_ts", pd.Series(0, index=F.index)) > 1, "rng")
    out["yields_down_and_stocks_down_prior_day"] = cond((F["tnx_chg1"] < -3) & (F["qqq_r1"] < -0.005))
    out["real_yield_above_2_5"] = cond(F["real10_lvl"] > 2.5)
    out["month_end_last_2_days"] = cond(F["month_end"] == 1)
    out["opex_day"] = cond(F["opex_day"] == 1)
    out["opex_day_range"] = cond(F["opex_day"] == 1, "rng")
    out["gap_up_over_0_5pct"] = cond(F["qqq_gap"] > 0.005)
    out["gap_down_over_0_5pct"] = cond(F["qqq_gap"] < -0.005)
    out["above_200dma"] = cond(F["qqq_ma200_gap"] > 0)
    out["netliq_falling_20d"] = cond(F["netliq_chg20"] < 0)
    out["sofr_above_iorb"] = cond(F["sofr_minus_iorb"] > 0)
    return out


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if (math.isnan(o) or math.isinf(o)) else round(float(o), 5)
    if isinstance(o, (np.integer,)):
        return int(o)
    return o


def analyze(yh, fred, cftc, fg, sources):
    F = build(yh, fred, cftc, fg)
    W = week_frame(F, yh["Close"], yh["Open"])
    table, Z = feature_table(F, W)
    feats = [c for c in F.columns if c not in NOT_FEATURES]

    dir_all, _ = walk_forward(Z, F["d1"], feats, alpha=500.0)
    dir_sel, chosen = walk_forward(Z, F["d1"], feats, alpha=50.0, select=True)
    ZW = Z.reindex(W.index)
    wk_all, _ = walk_forward(ZW, W["w1"], feats, alpha=200.0, step=13, min_train=150)
    results = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sample": {"from": str(F.index[0].date()), "to": str(F.index[-1].date()), "days": int(len(F)),
                   "weeks": int(len(W))},
        "sources": sources,
        "features": table.to_dict(orient="records"),
        "models": {
            "daily_direction_all_features": direction_metrics(dir_all, F["d1"]),
            "daily_direction_selected_features": direction_metrics(dir_sel, F["d1"]),
            "daily_direction_engine_composite": direction_metrics(F["composite"], F["d1"]),
            "weekly_direction_all_features": direction_metrics(wk_all, W["w1"]),
            "movement_risk_range": range_model(F),
            "weekly_regime_model": weekly_model(F, W),
            "weekly_regime_score": regime_score(F, W),
        },
        "tables": {
            "weekly_by_nfci_change": tercile_table(F["nfci_chg"].reindex(W.index), W["w1"]),
            "weekly_by_real_yield_change": tercile_table(F["real10_chg5"].reindex(W.index), W["w1"]),
            "weekly_by_term_premium_change": tercile_table(F["term_premium_chg5"].reindex(W.index), W["w1"]),
            "range_by_vix_term_structure": tercile_table(F["vix_ts"], F["rng"]),
            "daily_by_fear_greed": tercile_table(F["fear_greed"], F["d1"]) if "fear_greed" in F else None,
            "range_daily_pct_quantiles": {str(q): float(F["rng"].quantile(q)) for q in (0.25, 0.5, 0.75, 0.9)},
        },
        "selected_feature_log": chosen[-8:],
        "hypotheses": hypotheses(F, W),
        "latest_feature_values": {k: F[k].dropna().iloc[-1] if F[k].notna().any() else None for k in feats},
    }
    return clean(results), F


def report(res):
    lines = ["# What helps an NQ read? Backtest results", "",
             f"Sample {res['sample']['from']} to {res['sample']['to']}: {res['sample']['days']} trading days, "
             f"{res['sample']['weeks']} weeks. Generated {res['generated_at_utc']}.", "",
             "IC = rank correlation with the target. |t| above about 3, the same sign in at least 3 of 4 periods, "
             "and a sensible story are needed before trusting an indicator (about 60 indicators were tested, so "
             "a few will look good by luck).", ""]
    feats = res["features"]
    for tgt, label in (("d1", "Daily direction (QQQ open to close)"), ("rng", "Movement risk (day's range)")):
        lines += [f"## {label}", "", "| Indicator | IC | t | same sign (of 4) | by period |", "|---|---|---|---|---|"]
        rows = [f for f in feats if f.get(f"{tgt}_t") is not None]
        rows.sort(key=lambda f: -abs(f[f"{tgt}_t"]))
        for f in rows[:25]:
            per = ", ".join("—" if p is None else f"{p:+.3f}" for p in f[f"{tgt}_by_period"])
            lines.append(f"| {f['feature']} | {f[f'{tgt}_ic']:+.3f} | {f[f'{tgt}_t']:+.1f} | "
                         f"{f[f'{tgt}_same_sign']} | {per} |")
        lines.append("")
    lines += ["## Weekly direction (Monday open to Friday close)", "", "| Indicator | IC | t |", "|---|---|---|"]
    rows = [f for f in feats if f.get("w1_t") is not None]
    rows.sort(key=lambda f: -abs(f["w1_t"]))
    for f in rows[:20]:
        lines.append(f"| {f['feature']} | {f['w1_ic']:+.3f} | {f['w1_t']:+.1f} |")
    lines += ["", "## Out-of-sample models", "", "```", json.dumps(res["models"], indent=1), "```", "",
              "## Tables", "", "```", json.dumps(res["tables"], indent=1), "```", "",
              "## UNPRICED's rules of thumb", "", "```", json.dumps(res["hypotheses"], indent=1), "```"]
    return "\n".join(lines)


def main():
    yh, ymiss = load_yahoo()
    fred, fmiss = load_fred()
    cftc, cds, ccode = load_cftc()
    fg = load_fear_greed()
    sources = {"yahoo_missing": ymiss, "fred_missing": fmiss, "cftc": {"dataset": cds, "code": ccode},
               "fear_greed": fg is not None}
    res, F = analyze(yh, fred, cftc, fg, sources)
    (ROOT / "results.json").write_text(json.dumps(res, indent=1))
    (ROOT / "REPORT.md").write_text(report(res))
    print(report(res)[:6000])


if __name__ == "__main__":
    main()
