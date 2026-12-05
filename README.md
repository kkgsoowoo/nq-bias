# NQ Bias

A personal website that shows a pre-market NQ bias every weekday morning, using UNPRICED's five-layer method.

The full setup guide is in your Claude doc "NQ Bias Website: Step-by-Step Setup Guide". Quick version:

```bash
cd ~/nq-bias
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then paste your FRED key into .env
python engine/run.py        # download data and score it
cd docs && python3 -m http.server 8000   # open http://localhost:8000
```

## Folders

| Path | What it is |
|---|---|
| `engine/config.py` | Inputs, weights and thresholds. Edit this to change the method |
| `engine/fetch.py` | Downloads data from Yahoo Finance, FRED and Wikipedia into `raw/` |
| `engine/score.py` | Scores the five layers and writes `docs/data/today.json` and `history.json` |
| `engine/run.py` | Runs fetch, then score |
| `docs/` | The website (GitHub Pages serves this folder) |
| `docs/data/events.json` | This week's releases and Fed odds. Update every Sunday |
| `.github/workflows/update.yml` | Runs the engine at 4:45 AM B.C. time on weekdays |
| `METHOD.md` | The rules in plain English |

Personal dashboard, not financial advice.
