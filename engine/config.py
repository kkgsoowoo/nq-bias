"""
Settings for the NQ bias engine.
Everything you might want to change (inputs, weights, thresholds) lives in this file.
"""

# ---------------------------------------------------------------------------
# Scoring settings
# ---------------------------------------------------------------------------
LOOKBACK_DAYS = 60       # a z-score compares today's move with the last 60 days of moves
MIN_HISTORY = 20         # skip an input if it has fewer days of history than this
Z_CLIP = 3.0             # cap every z-score at +/- 3 so one wild move can't dominate
LONG_THRESHOLD = 0.5     # composite score above this = long bias
SHORT_THRESHOLD = -0.5   # composite score below this = short bias
HISTORY_PERIOD = "2y"    # how much daily history to download (1-year returns need more than a year)
STALE_DAYS = 4           # warn if an input's latest data point is older than this

# ---------------------------------------------------------------------------
# The five layers (UNPRICED's method). Semis count double.
#
# kind:    "pct"     daily % change of one symbol
#          "spread"  daily % change of `symbol` minus daily % change of `vs`
#          "basket"  average daily % change of several symbols
#          "breadth" share of Nasdaq-100 stocks that rose, minus 50 (percentage points)
# sign:    +1 if a rise in this input is good for NQ, -1 if a rise is bad for NQ
# good:    plain-English note shown on the website
# ---------------------------------------------------------------------------
LAYERS = [
    {
        "key": "rates", "name": "Rates", "weight": 1,
        "question": "How hard are rates pulling on growth?",
        "inputs": [
            {"name": "10Y note futures", "kind": "pct", "symbol": "ZN=F", "sign": +1,
             "good": "rising (yields falling)"},
            {"name": "2Y note futures", "kind": "pct", "symbol": "ZT=F", "sign": +1,
             "good": "rising (yields falling)"},
        ],
    },
    {
        "key": "inflation", "name": "Inflation inputs", "weight": 1,
        "question": "What's feeding inflation?",
        "inputs": [
            {"name": "Crude oil", "kind": "pct", "symbol": "CL=F", "sign": -1, "good": "falling"},
            {"name": "US dollar index", "kind": "pct", "symbol": "DX-Y.NYB", "sign": -1, "good": "falling"},
        ],
    },
    {
        "key": "systemic", "name": "Systemic risk", "weight": 1,
        "question": "Is the whole system breaking?",
        "inputs": [
            {"name": "VIX", "kind": "pct", "symbol": "^VIX", "sign": -1, "good": "falling"},
            {"name": "High-yield bonds (HYG)", "kind": "pct", "symbol": "HYG", "sign": +1, "good": "rising"},
            {"name": "USD/JPY", "kind": "pct", "symbol": "JPY=X", "sign": +1,
             "good": "steady or rising (no yen spike)"},
        ],
    },
    {
        "key": "rotation", "name": "Rotation", "weight": 1,
        "question": "Is money leaving stocks, or just tech?",
        "inputs": [
            {"name": "QQQ vs equal-weight S&P (RSP)", "kind": "spread", "symbol": "QQQ", "vs": "RSP",
             "sign": +1, "good": "QQQ leading"},
            {"name": "QQQ vs small caps (IWM)", "kind": "spread", "symbol": "QQQ", "vs": "IWM",
             "sign": +1, "good": "QQQ leading"},
            {"name": "Growth vs value (IWF vs IWD)", "kind": "spread", "symbol": "IWF", "vs": "IWD",
             "sign": +1, "good": "growth leading"},
        ],
    },
    {
        "key": "semis", "name": "Semis", "weight": 2,
        "question": "Is NQ's engine healthy?",
        "inputs": [
            {"name": "SMH vs QQQ", "kind": "spread", "symbol": "SMH", "vs": "QQQ", "sign": +1,
             "good": "SMH leading"},
            {"name": "Chip leaders (NVDA, AVGO, AMD, MU, TSM)", "kind": "basket",
             "symbols": ["NVDA", "AVGO", "AMD", "MU", "TSM"], "sign": +1, "good": "rising"},
            {"name": "Nasdaq-100 breadth", "kind": "breadth", "sign": +1,
             "good": "more stocks up than down"},
        ],
    },
]

# Extra symbols shown on the website (not scored)
SEMIS_WATCH = ["NVDA", "AVGO", "AMD", "MU", "TSM", "ASML", "AMAT", "LRCX", "KLAC",
               "INTC", "ARM", "QCOM", "SMH", "SOXX"]
NQ_SYMBOL = "NQ=F"        # front-month Nasdaq-100 futures on Yahoo Finance
OUTCOME_SYMBOL = "QQQ"    # QQQ open -> close = how the NQ cash session went

# FRED series shown in the "Rates and credit" card (levels, not scored: FRED updates a day late)
FRED_SERIES = {
    "DGS2": "2-year Treasury yield",
    "DGS10": "10-year Treasury yield",
    "DFII10": "10-year real yield (TIPS)",
    "T10Y2Y": "10Y minus 2Y",
    "BAMLH0A0HYM2": "High-yield credit spread",
}

# Nasdaq-100 member list for breadth. The engine reads it from Wikipedia each run;
# if that fails it falls back to this partial list (and the site shows a warning).
NDX_WIKI_URL = "https://en.wikipedia.org/wiki/Nasdaq-100"
NDX_FALLBACK = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "AVGO", "TSLA", "COST",
    "NFLX", "AMD", "PEP", "ADBE", "CSCO", "TMUS", "INTU", "QCOM", "TXN", "AMGN",
    "ISRG", "AMAT", "BKNG", "HON", "CMCSA", "MU", "LRCX", "ADI", "PANW", "KLAC",
    "ADP", "VRTX", "GILD", "SBUX", "MDLZ", "MELI", "REGN", "SNPS", "CDNS", "INTC",
    "MRVL", "CRWD", "ORLY", "CTAS", "ASML", "ABNB", "FTNT", "MAR", "CSX", "PYPL",
    "WDAY", "ADSK", "NXPI", "MNST", "PCAR", "CPRT", "AEP", "ROST", "PAYX", "KDP",
    "FAST", "ODFL", "EA", "DDOG", "EXC", "XEL", "CTSH", "KHC", "IDXX", "TTWO",
    "ON", "DXCM", "ZS", "BIIB", "MCHP", "ARM", "PLTR", "APP", "DASH", "MSTR",
]


# ---------------------------------------------------------------------------
# Context panels (shown on the site, saved daily for research, not scored yet)
# ---------------------------------------------------------------------------
BENCHMARK = "SPY"

# UNPRICED's factor dashboard: each ETF measured against SPY
FACTORS = {
    "IWD": "Value", "IWF": "Growth", "MTUM": "Momentum", "QUAL": "Quality",
    "USMV": "Low volatility", "VYM": "High dividend", "IJR": "Small caps",
    "PKW": "Buybacks", "CSD": "Spin-offs", "IPO": "IPOs", "PSP": "Private equity",
    "GURU": "Hedge fund picks",
}

# Sector ETFs, measured against SPY
SECTORS = {
    "XLK": "Technology", "XLC": "Communication", "XLY": "Consumer discretionary",
    "XLP": "Consumer staples", "XLE": "Energy", "XLF": "Financials", "XLV": "Health care",
    "XLI": "Industrials", "XLB": "Materials", "XLRE": "Real estate", "XLU": "Utilities",
}

# Return windows in trading days
WINDOWS = {"1D": 1, "1W": 5, "1M": 21, "3M": 63, "1Y": 252}

# Full Treasury yield curve from FRED
YIELD_CURVE = {
    "DGS1MO": "1M", "DGS3MO": "3M", "DGS6MO": "6M", "DGS1": "1Y", "DGS2": "2Y", "DGS3": "3Y",
    "DGS5": "5Y", "DGS7": "7Y", "DGS10": "10Y", "DGS20": "20Y", "DGS30": "30Y",
}

# Relative volume: today's volume / average of the previous 20 days
RVOL_DAYS = 20
HEAVY_RVOL = 1.5     # flag a stock as trading on heavy volume above this

# Semis valuations (from Yahoo; can be patchy)
VALUATION_SYMBOLS = ["NVDA", "AVGO", "AMD", "MU", "TSM", "ASML", "AMAT", "LRCX", "KLAC",
                     "INTC", "ARM", "QCOM", "MRVL", "TXN", "ADI"]


# ---------------------------------------------------------------------------
# Extra context (added after the 2008-2026 backtest in research/REPORT.md)
# ---------------------------------------------------------------------------
# Overnight global tape: (symbol, name, group). Asia closes before the New York open.
GLOBAL_MARKETS = [
    ("^N225", "Nikkei 225 (Japan)", "Asia"), ("^KS11", "KOSPI (Korea)", "Asia"),
    ("^TWII", "TAIEX (Taiwan)", "Asia"), ("^HSI", "Hang Seng (Hong Kong)", "Asia"),
    ("000001.SS", "Shanghai Composite", "Asia"),
    ("^GDAXI", "DAX (Germany)", "Europe"), ("^STOXX50E", "Euro Stoxx 50", "Europe"),
    ("^FTSE", "FTSE 100 (UK)", "Europe"),
    ("JPY=X", "USD/JPY", "Currencies"), ("CNY=X", "USD/CNY", "Currencies"), ("EURUSD=X", "EUR/USD", "Currencies"),
    ("GC=F", "Gold", "Commodities"), ("HG=F", "Copper", "Commodities"), ("CL=F", "Crude oil", "Commodities"),
    ("BTC-USD", "Bitcoin", "Crypto"),
]
ASIA_FOR_RANGE = ["^N225", "^KS11", "^TWII", "^HSI", "000001.SS"]

# Inputs for the expected-range and weekly models
MODEL_SYMBOLS = ["^VIX3M", "^VXN", "^MOVE", "^TNX", "IEF", "LQD", "QQEW"]
CONTEXT_SYMBOLS = sorted({s for s, _, _ in GLOBAL_MARKETS} | set(MODEL_SYMBOLS))

# Liquidity, financial conditions and credit from FRED (context + weekly model)
FRED_EXTRA = {
    "WALCL": "Fed total assets", "WRESBAL": "Bank reserves at the Fed", "WTREGEN": "Treasury cash (TGA)",
    "RRPONTSYD": "Overnight reverse repo", "SOFR": "SOFR", "IORB": "Interest on reserves",
    "NFCI": "Chicago Fed financial conditions", "STLFSI4": "St. Louis Fed stress index",
    "T10YIE": "10-year breakeven inflation", "THREEFYTP10": "10-year term premium",
    "BAA10Y": "Baa corporate spread", "T10Y3M": "10Y minus 3M", "ICSA": "Jobless claims",
}

# CFTC Traders in Financial Futures: E-mini Nasdaq-100
CFTC_DATASET = "gpe5-46if"
CFTC_NQ_CODE = "209742"

RESEARCH_RESULTS = "research/results.json"
