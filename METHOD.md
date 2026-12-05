# The method (what the engine does)

This is UNPRICED's top-down method turned into fixed rules, so the website gives the same answer every morning from the same data.

## The question

Is today a Nasdaq problem, a whole-market problem, or neither? Rates and inflation set the backdrop. The systemic check rules out a crash. Rotation shows whether money is leaving stocks or just tech. Semis show whether NQ's engine is healthy. Semis count double.

## The five layers

| Layer | Weight | Inputs | Good for NQ when |
|---|---|---|---|
| Rates | 1 | 10Y note futures (ZN=F), 2Y note futures (ZT=F) | Note futures rising = yields falling |
| Inflation inputs | 1 | Crude oil (CL=F), dollar index (DX-Y.NYB) | Falling |
| Systemic risk | 1 | VIX, high-yield bonds (HYG), USD/JPY | VIX down, HYG up, no yen spike |
| Rotation | 1 | QQQ vs RSP, QQQ vs IWM, growth (IWF) vs value (IWD) | QQQ and growth leading |
| Semis | 2 | SMH vs QQQ; NVDA, AVGO, AMD, MU, TSM average; Nasdaq-100 breadth | Semis leading, more NDX stocks up |

Change any of this in `engine/config.py`.

## The math

1. **Daily move.** For each input: today's % change (or the gap between two % changes for "vs" inputs). Breadth = (share of Nasdaq-100 stocks up) minus 50.
2. **Z-score.** How unusual is that move compared with the last 60 days?
   `z = (today's move - average of last 60 moves) / standard deviation of last 60 moves`, capped at +/- 3.
3. **Point it at NQ.** Flip the sign where a rise is bad for NQ (oil, dollar, VIX), so positive always means good for NQ.
4. **Layer score** = average of its inputs.
5. **Composite** = weighted average of the layers (semis x2).
6. **Label:** above +0.5 = Long bias, below -0.5 = Short bias, otherwise Neutral.
7. **Agreement** = how many layers point the same way as the composite (layers between -0.3 and +0.3 don't count).
8. **Divergence flag:** semis at least 1.0 one way while the other layers average at least 0.3 the other way.

## Timing

The engine runs at 4:45 AM B.C. time on weekdays. Futures (rates, oil, dollar, NQ) include the overnight session. Stocks, ETFs, VIX and breadth use the previous close, like UNPRICED's "yesterday" read. Run it after 4 PM New York time and it labels the bias for the next session.

## Event windows

`docs/data/events.json` lists the week's releases in New York time. The site shows a red "Stand aside" banner from 5 minutes before to 15 minutes after each medium or high impact release.

## Data checks

The site lists problems it finds: a missing symbol, data older than 4 days, a move bigger than 5 standard deviations, missing FRED data, or a partial Nasdaq-100 list.

## History

Every run saves the day's bias. The next run fills in what QQQ did from the open to the close, and marks the call right or wrong.
