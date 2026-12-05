"""
Step 1 of the engine: download everything and save it to the raw/ folder.

    python engine/fetch.py

Sources:
  - Yahoo Finance (via the yfinance package): futures, ETFs, stocks, FX, VIX
  - FRED (St. Louis Fed): Treasury yields, real yield, credit spread. Needs FRED_API_KEY in .env
  - Wikipedia: the current Nasdaq-100 member list (for breadth)
"""
import io
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

import config

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
HEADERS = {"User-Agent": "nq-bias/1.0 (personal market dashboard; https://github.com) python-requests"}
NASDAQ_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120 Safari/537.36",
    "Accept": "application/json",
}


def load_env():
    """Read KEY=VALUE lines from .env into the environment (no extra package needed)."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_ndx_tickers():
    """Current Nasdaq-100 members: Nasdaq's own list first, then Wikipedia, then the fallback list."""
    try:
        resp = requests.get("https://api.nasdaq.com/api/quote/list-type/nasdaq100",
                            headers=NASDAQ_HEADERS, timeout=20)
        resp.raise_for_status()
        rows = resp.json()["data"]["data"]["rows"]
        tickers = [r["symbol"].strip().replace(".", "-") for r in rows if r.get("symbol")]
        if 90 <= len(tickers) <= 110:
            return tickers, "nasdaq"
        print(f"  ! Nasdaq list had {len(tickers)} tickers; trying Wikipedia")
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Could not read Nasdaq-100 list from Nasdaq ({exc}); trying Wikipedia")
    try:
        resp = requests.get(config.NDX_WIKI_URL, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        html = resp.text
        for table in pd.read_html(io.StringIO(html)):
            cols = {str(c).strip().lower(): c for c in table.columns}
            col = cols.get("ticker") or cols.get("symbol")
            if col is not None and 90 <= len(table) <= 110:
                tickers = [str(t).strip().replace(".", "-") for t in table[col].dropna()]
                return tickers, "wikipedia"
    except Exception as exc:  # noqa: BLE001 - any failure falls back
        print(f"  ! Could not read Nasdaq-100 list from Wikipedia ({exc})")
    print("  ! No Nasdaq-100 list found online; using fallback list")
    return list(config.NDX_FALLBACK), "fallback"


def all_symbols(ndx):
    symbols = (set(ndx) | set(config.SEMIS_WATCH) | {config.NQ_SYMBOL, config.OUTCOME_SYMBOL, config.BENCHMARK}
               | set(config.FACTORS) | set(config.SECTORS) | set(config.VALUATION_SYMBOLS)
               | set(config.CONTEXT_SYMBOLS))
    for layer in config.LAYERS:
        for inp in layer["inputs"]:
            for key in ("symbol", "vs"):
                if inp.get(key):
                    symbols.add(inp[key])
            symbols.update(inp.get("symbols", []))
    return sorted(symbols)


def download_daily(symbols):
    """Daily Open/High/Low/Close/Volume for every symbol, saved as one CSV per field."""
    df = yf.download(symbols, period=config.HISTORY_PERIOD, interval="1d", auto_adjust=True,
                     group_by="column", multi_level_index=True, progress=False, threads=True)
    if df is None or df.empty:
        raise RuntimeError("Yahoo Finance returned no daily data. Check your internet connection.")
    got = []
    for field in ("Open", "High", "Low", "Close", "Volume"):
        table = df[field] if isinstance(df.columns, pd.MultiIndex) else df[[field]]
        table = table.dropna(axis=1, how="all")
        table.index = pd.to_datetime(table.index).strftime("%Y-%m-%d")
        table.index.name = "date"
        table.to_csv(RAW / f"daily_{field.lower()}.csv")
        if field == "Close":
            got = list(table.columns)
    missing = sorted(set(symbols) - set(got))
    return got, missing


def download_nq_intraday():
    """15-minute NQ bars for the last 5 days (for prior-session and overnight levels)."""
    df = yf.download(config.NQ_SYMBOL, period="5d", interval="15m", prepost=True, auto_adjust=False,
                     multi_level_index=False, progress=False)
    if df is None or df.empty:
        print("  ! No intraday NQ data; levels will be missing")
        return False
    df = df[["Open", "High", "Low", "Close"]].dropna()
    df.index = pd.to_datetime(df.index)
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    df.index = df.index.tz_convert("America/New_York")
    df.index.name = "time"
    df.to_csv(RAW / "nq_intraday.csv")
    return True


def fetch_fred():
    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        print("  ! FRED_API_KEY not set; skipping the rates and credit card")
        return False
    start = (date.today() - timedelta(days=400)).isoformat()
    frames = []
    ids = list(config.FRED_SERIES) + [k for k in config.YIELD_CURVE if k not in config.FRED_SERIES]
    ids += [k for k in config.FRED_EXTRA if k not in ids]
    for series_id in ids:
        resp = requests.get(
            "https://api.stlouisfed.org/fred/series/observations",
            params={"series_id": series_id, "api_key": key, "file_type": "json",
                    "observation_start": start},
            timeout=20,
        )
        if resp.status_code != 200:
            print(f"  ! FRED {series_id} failed ({resp.status_code}): {resp.text[:120]}")
            continue
        obs = resp.json().get("observations", [])
        s = pd.Series({o["date"]: (float(o["value"]) if o["value"] not in (".", "") else None) for o in obs},
                      name=series_id, dtype="float64")
        frames.append(s)
    if not frames:
        return False
    fred = pd.concat(frames, axis=1).sort_index()
    fred.index.name = "date"
    fred.to_csv(RAW / "fred.csv")
    return True


def fetch_valuations():
    """Forward P/E (next year's analyst estimate) and PEG ratio for the semis list, from Nasdaq."""
    out = {}
    for sym in config.VALUATION_SYMBOLS:
        try:
            resp = requests.get(f"https://api.nasdaq.com/api/analyst/{sym}/peg-ratio",
                                headers=NASDAQ_HEADERS, timeout=20)
            resp.raise_for_status()
            data = resp.json().get("data") or {}
            chart = ((data.get("per") or {}).get("peRatioChart")) or []
            estimates = [p for p in chart if "Estimate" in str(p.get("x"))]
            actual = [p for p in chart if "Actual" in str(p.get("x"))]
            out[sym] = {
                "forward_pe": estimates[0]["y"] if estimates else None,
                "forward_label": estimates[0]["x"] if estimates else None,
                "trailing_pe": actual[-1]["y"] if actual else None,
                "peg": (data.get("pegr") or {}).get("pegValue"),
            }
        except Exception as exc:  # noqa: BLE001
            print(f"  ! Valuation for {sym} failed ({exc})")
    (RAW / "valuations.json").write_text(json.dumps(out, indent=1))
    return sum(1 for v in out.values() if v.get("forward_pe") is not None)


def main():
    load_env()
    RAW.mkdir(exist_ok=True)
    print("Fetching data...")
    ndx, ndx_source = get_ndx_tickers()
    print(f"  Nasdaq-100 list: {len(ndx)} tickers ({ndx_source})")
    symbols = all_symbols(ndx)
    got, missing = download_daily(symbols)
    print(f"  Daily data: {len(got)} of {len(symbols)} symbols")
    if missing:
        print(f"  ! Missing: {', '.join(missing)}")
    intraday_ok = download_nq_intraday()
    fred_ok = fetch_fred()
    n_val = fetch_valuations()
    print(f"  Valuations: {n_val} of {len(config.VALUATION_SYMBOLS)}")
    import extras  # noqa: PLC0415
    extras.fetch_cftc(RAW)
    extras.fetch_fear_greed(RAW)
    meta = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ndx_tickers": ndx,
        "ndx_source": ndx_source,
        "missing_symbols": missing,
        "nq_intraday": intraday_ok,
        "fred": fred_ok,
    }
    (RAW / "meta.json").write_text(json.dumps(meta, indent=2))
    print("  Saved to raw/")
    return meta


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"FETCH FAILED: {exc}")
        sys.exit(1)
