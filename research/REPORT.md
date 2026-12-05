# What helps an NQ read? Backtest results

Sample 2008-01-02 to 2026-12-04: 4762 trading days, 988 weeks. Generated 2026-12-05T09:01:10+00:00.

IC = rank correlation with the target. |t| above about 3, the same sign in at least 3 of 4 periods, and a sensible story are needed before trusting an indicator (about 60 indicators were tested, so a few will look good by luck).

## Daily direction (QQQ open to close)

| Indicator | IC | t | same sign (of 4) | by period |
|---|---|---|---|---|
| nfci_chg | -0.050 | -3.4 | 4 | -0.074, -0.051, -0.048, -0.036 |
| dxy_r1 | -0.037 | -2.6 | 3 | -0.048, +0.014, -0.077, -0.035 |
| real10_chg5 | -0.037 | -2.5 | 3 | +0.020, -0.035, -0.057, -0.070 |
| term_premium_chg5 | -0.037 | -2.5 | 3 | +0.045, -0.062, -0.034, -0.094 |
| opex_day | -0.037 | -2.5 | 3 | -0.057, +0.003, -0.050, -0.041 |
| term_premium_lvl | -0.030 | -2.0 | 4 | -0.015, -0.037, -0.018, -0.050 |
| tga_chg20 | -0.029 | -2.0 | 4 | -0.084, -0.002, -0.004, -0.012 |
| qqew_qqq_rel1 | +0.029 | +1.9 | 4 | +0.009, +0.003, +0.074, +0.030 |
| qqq_ma200_gap | -0.028 | -1.9 | 3 | +0.019, -0.082, -0.066, -0.009 |
| tnx_chg5 | -0.028 | -1.9 | 3 | +0.046, -0.050, -0.039, -0.070 |
| month_end | -0.026 | -1.8 | 4 | -0.051, -0.027, -0.001, -0.011 |
| hyg_ief_rel5 | -0.026 | -1.8 | 3 | +0.007, -0.039, -0.043, -0.034 |
| tnx_lvl | -0.024 | -1.7 | 4 | -0.006, -0.043, -0.028, -0.035 |
| real10_lvl | -0.024 | -1.7 | 4 | -0.002, -0.029, -0.025, -0.025 |
| vxn_vix | -0.024 | -1.6 | 4 | -0.009, -0.006, -0.037, -0.042 |
| taiex_r | +0.023 | +1.6 | 4 | +0.026, +0.025, +0.025, +0.024 |
| qqq_iwm_rel5 | +0.023 | +1.6 | 3 | +0.086, +0.041, -0.069, +0.034 |
| dxy_r5 | -0.022 | -1.5 | 4 | -0.015, -0.021, -0.048, -0.005 |
| oil_r1 | +0.022 | +1.5 | 3 | +0.053, +0.014, +0.025, -0.003 |
| rng_avg5 | +0.021 | +1.5 | 3 | -0.028, +0.083, +0.022, +0.019 |
| friday | -0.021 | -1.4 | 4 | -0.019, -0.008, -0.016, -0.042 |
| gold_r1 | +0.020 | +1.4 | 3 | -0.002, +0.003, +0.091, +0.003 |
| month_start | +0.020 | +1.4 | 2 | +0.031, -0.016, -0.005, +0.056 |
| cftc_dealer_net | +0.019 | +1.3 | 3 | +0.054, +0.017, +0.027, -0.006 |
| fear_greed | -0.036 | -1.3 | 2 | —, —, -0.058, -0.035 |

## Movement risk (day's range)

| Indicator | IC | t | same sign (of 4) | by period |
|---|---|---|---|---|
| vix_lvl | +0.505 | +34.4 | 4 | +0.618, +0.490, +0.544, +0.459 |
| rng_avg5 | +0.448 | +30.5 | 4 | +0.514, +0.428, +0.546, +0.459 |
| vix_ts | +0.423 | +28.8 | 4 | +0.428, +0.400, +0.478, +0.490 |
| rng_avg20 | +0.400 | +27.2 | 4 | +0.500, +0.325, +0.484, +0.406 |
| rng_prev | +0.389 | +26.5 | 4 | +0.418, +0.374, +0.524, +0.363 |
| qqq_ma50_gap | -0.373 | -25.4 | 4 | -0.281, -0.454, -0.427, -0.384 |
| qqq_ma200_gap | -0.373 | -25.2 | 4 | -0.415, -0.420, -0.272, -0.420 |
| nfci_lvl | +0.370 | +25.2 | 4 | +0.511, +0.321, +0.278, +0.502 |
| stress_lvl | +0.285 | +19.4 | 4 | +0.436, +0.318, +0.136, +0.293 |
| qqq_r5 | -0.270 | -18.4 | 4 | -0.214, -0.339, -0.325, -0.255 |
| abs_gap | +0.277 | +17.3 | 4 | +0.354, +0.232, +0.355, +0.227 |
| move_lvl | +0.232 | +15.8 | 4 | +0.323, +0.169, +0.077, +0.471 |
| qqq_r1 | -0.180 | -12.2 | 4 | -0.178, -0.227, -0.188, -0.150 |
| lqd_ief_rel5 | -0.170 | -11.6 | 4 | -0.143, -0.123, -0.250, -0.217 |
| cftc_am_net_z | -0.164 | -11.1 | 4 | -0.350, -0.193, -0.253, -0.163 |
| hyg_ief_rel5 | -0.163 | -11.1 | 4 | -0.199, -0.169, -0.243, -0.112 |
| nfci_chg | +0.150 | +10.2 | 4 | +0.116, +0.169, +0.157, +0.161 |
| vxn_vix | -0.148 | -10.1 | 4 | -0.446, -0.016, -0.114, -0.057 |
| cftc_am_net | -0.143 | -9.8 | 4 | -0.412, -0.017, -0.212, -0.229 |
| baa_spread_chg5 | +0.141 | +9.6 | 4 | +0.123, +0.092, +0.239, +0.177 |
| asia_avg_r | -0.136 | -9.2 | 4 | -0.133, -0.181, -0.152, -0.103 |
| oil_r5 | -0.133 | -9.1 | 4 | -0.171, -0.108, -0.198, -0.102 |
| nikkei_r | -0.131 | -9.0 | 4 | -0.162, -0.162, -0.131, -0.099 |
| fear_greed | -0.237 | -8.8 | 2 | —, —, -0.151, -0.267 |
| opex_day | +0.124 | +8.5 | 3 | +0.370, +0.001, -0.089, +0.140 |

## Weekly direction (Monday open to Friday close)

| Indicator | IC | t |
|---|---|---|
| nfci_chg | -0.165 | -5.1 |
| term_premium_lvl | -0.097 | -3.0 |
| tnx_lvl | -0.085 | -2.6 |
| real10_chg5 | -0.084 | -2.6 |
| real10_lvl | -0.082 | -2.5 |
| vxn_vix | -0.077 | -2.4 |
| gold_r1 | +0.076 | +2.3 |
| term_premium_chg5 | -0.074 | -2.3 |
| oil_r5 | -0.074 | -2.3 |
| claims_4wk_chg | -0.073 | -2.3 |
| friday | -0.071 | -2.2 |
| opex_week | -0.071 | -2.2 |
| tnx_chg5 | -0.069 | -2.1 |
| tga_chg20 | -0.065 | -2.0 |
| opex_day | -0.060 | -1.9 |
| baa_spread_chg5 | -0.058 | -1.8 |
| curve_10y3m | -0.058 | -1.8 |
| usdjpy_r5 | -0.057 | -1.8 |
| copper_gold_chg5 | -0.052 | -1.6 |
| zn_r1 | +0.049 | +1.5 |

## Out-of-sample models

```
{
 "daily_direction_all_features": {
  "n": 3753,
  "hit_rate": 0.51052,
  "ic": 0.03861,
  "ic_t": 2.36558,
  "always_long_hit": 0.53877,
  "strategy_sharpe": 0.48618,
  "buy_hold_sharpe": 0.38296,
  "hit_rate_top30pct_confidence": 0.51954,
  "hit_by_year": {
   "2012": 0.448,
   "2013": 0.48016,
   "2014": 0.50397,
   "2015": 0.55952,
   "2016": 0.48413,
   "2017": 0.49402,
   "2018": 0.54582,
   "2019": 0.53968,
   "2020": 0.56917,
   "2021": 0.55952,
   "2022": 0.46614,
   "2023": 0.488,
   "2024": 0.55159,
   "2025": 0.484,
   "2026": 0.48069
  }
 },
 "daily_direction_selected_features": {
  "n": 3753,
  "hit_rate": 0.52651,
  "ic": 0.03453,
  "ic_t": 2.11557,
  "always_long_hit": 0.53877,
  "strategy_sharpe": 0.59086,
  "buy_hold_sharpe": 0.38296,
  "hit_rate_top30pct_confidence": 0.52753,
  "hit_by_year": {
   "2012": 0.512,
   "2013": 0.46032,
   "2014": 0.52381,
   "2015": 0.50794,
   "2016": 0.53175,
   "2017": 0.59761,
   "2018": 0.5498,
   "2019": 0.52778,
   "2020": 0.56522,
   "2021": 0.46825,
   "2022": 0.48606,
   "2023": 0.58,
   "2024": 0.52381,
   "2025": 0.584,
   "2026": 0.47639
  }
 },
 "daily_direction_engine_composite": {
  "n": 4762,
  "hit_rate": 0.50966,
  "ic": 0.00859,
  "ic_t": 0.59252,
  "always_long_hit": 0.53465,
  "strategy_sharpe": 0.12661,
  "buy_hold_sharpe": 0.29816,
  "hit_rate_top30pct_confidence": 0.50035,
  "hit_by_year": {
   "2008": 0.52964,
   "2009": 0.53175,
   "2010": 0.4881,
   "2011": 0.5,
   "2012": 0.516,
   "2013": 0.4881,
   "2014": 0.48016,
   "2015": 0.54762,
   "2016": 0.4881,
   "2017": 0.50199,
   "2018": 0.50598,
   "2019": 0.50397,
   "2020": 0.49012,
   "2021": 0.53175,
   "2022": 0.53785,
   "2023": 0.524,
   "2024": 0.48413,
   "2025": 0.52,
   "2026": 0.51502
  }
 },
 "weekly_direction_all_features": {
  "n": 779,
  "hit_rate": 0.56739,
  "ic": 0.15938,
  "ic_t": 4.4485,
  "always_long_hit": 0.59435,
  "strategy_sharpe": 2.30822,
  "buy_hold_sharpe": 2.16444,
  "hit_rate_top30pct_confidence": 0.6453,
  "hit_by_year": {
   "2012": 0.39623,
   "2013": 0.53846,
   "2014": 0.57692,
   "2015": 0.69231,
   "2016": 0.53846,
   "2017": 0.65385,
   "2018": 0.64151,
   "2019": 0.65385,
   "2020": 0.55769,
   "2021": 0.59615,
   "2022": 0.5,
   "2023": 0.55769,
   "2024": 0.5283,
   "2025": 0.57692,
   "2026": 0.5
  }
 },
 "movement_risk_range": {
  "features": [
   "vix_lvl",
   "rng_prev",
   "rng_avg5",
   "rng_avg20",
   "abs_gap",
   "vix_ts",
   "move_lvl",
   "vxn_vix",
   "monday",
   "friday",
   "opex_day",
   "month_end",
   "asia_abs"
  ],
  "oos_n": 3753,
  "oos_r2_log_range": 0.50716,
  "naive_r2_log_range": 0.3249,
  "oos_corr_range": 0.70598,
  "oos_share_inside_10_90_band": 0.77351,
  "coef": {
   "intercept": -6.91011,
   "vix_lvl": 0.60144,
   "rng_prev": 0.08482,
   "rng_avg5": 0.20936,
   "rng_avg20": -0.01512,
   "abs_gap": 0.04234,
   "vix_ts": 1.20377,
   "move_lvl": 0.07705,
   "vxn_vix": 0.70896,
   "monday": -0.02625,
   "friday": -0.01615,
   "opex_day": -0.03573,
   "month_end": -0.01016,
   "asia_abs": 1.69281
  },
  "feature_means": {
   "vix_lvl": 2.93042,
   "rng_prev": -4.33111,
   "rng_avg5": -4.28376,
   "rng_avg20": -4.26163,
   "abs_gap": -5.72332,
   "vix_ts": 0.90737,
   "move_lvl": 4.40526,
   "vxn_vix": 1.1649,
   "monday": 0.0754,
   "friday": 0.22892,
   "opex_day": 0.05456,
   "month_end": 0.09921,
   "asia_abs": 0.00728
  },
  "resid_q10": -0.46113,
  "resid_q50": -0.01314,
  "resid_q90": 0.49085
 },
 "weekly_regime_model": {
  "n": 779,
  "hit_rate": 0.58922,
  "ic": 0.17418,
  "ic_t": 4.86142,
  "always_long_hit": 0.59435,
  "strategy_sharpe": 3.03109,
  "buy_hold_sharpe": 2.16444,
  "hit_rate_top30pct_confidence": 0.6453,
  "hit_by_year": {
   "2012": 0.62264,
   "2013": 0.61538,
   "2014": 0.51923,
   "2015": 0.48077,
   "2016": 0.63462,
   "2017": 0.59615,
   "2018": 0.58491,
   "2019": 0.67308,
   "2020": 0.65385,
   "2021": 0.61538,
   "2022": 0.51923,
   "2023": 0.63462,
   "2024": 0.56604,
   "2025": 0.63462,
   "2026": 0.47917
  },
  "mean_week_when_model_up_pct": 0.55637,
  "up_share_when_model_up": 0.62435,
  "n_model_up": 575,
  "mean_week_when_model_down_pct": -0.25494,
  "up_share_when_model_down": 0.5098,
  "n_model_down": 204,
  "terciles": [
   {
    "name": "weakest third",
    "mean_week_pct": -0.11733,
    "up_share": 0.51154,
    "n": 260
   },
   {
    "name": "middle third",
    "mean_week_pct": 0.2914,
    "up_share": 0.61004,
    "n": 259
   },
   {
    "name": "strongest third",
    "mean_week_pct": 0.85745,
    "up_share": 0.66154,
    "n": 260
   }
  ],
  "cutoffs": [
   0.00068,
   0.0039
  ],
  "production": {
   "features": [
    "nfci_chg",
    "real10_chg5",
    "term_premium_chg5",
    "tnx_chg5",
    "dxy_r5",
    "claims_4wk_chg",
    "baa_spread_chg5",
    "oil_r5",
    "copper_gold_chg5",
    "qqq_r5"
   ],
   "mean": {
    "nfci_chg": -0.00096,
    "real10_chg5": 0.07404,
    "term_premium_chg5": -0.00728,
    "tnx_chg5": 0.11866,
    "dxy_r5": 0.00045,
    "claims_4wk_chg": 0.04545,
    "baa_spread_chg5": -0.04665,
    "oil_r5": 0.00213,
    "copper_gold_chg5": -0.00083,
    "qqq_r5": 0.0033
   },
   "std": {
    "nfci_chg": 0.03541,
    "real10_chg5": 11.84998,
    "term_premium_chg5": 6.33678,
    "tnx_chg5": 12.36557,
    "dxy_r5": 0.01055,
    "claims_4wk_chg": 0.93263,
    "baa_spread_chg5": 8.86434,
    "oil_r5": 0.05804,
    "copper_gold_chg5": 0.0389,
    "qqq_r5": 0.02893
   },
   "coef": {
    "intercept": 0.00297,
    "nfci_chg": -0.00739,
    "real10_chg5": -0.0002,
    "term_premium_chg5": -0.00158,
    "tnx_chg5": 0.00018,
    "dxy_r5": -0.00029,
    "claims_4wk_chg": 0.00233,
    "baa_spread_chg5": 0.00094,
    "oil_r5": -0.00136,
    "copper_gold_chg5": -0.00245,
    "qqq_r5": -0.00259
   },
   "cutoffs": [
    0.00086,
    0.00506
   ]
  }
 },
 "weekly_regime_score": {
  "n": 779,
  "hit_rate": 0.56996,
  "ic": 0.17457,
  "ic_t": 4.87246,
  "always_long_hit": 0.59435,
  "strategy_sharpe": 2.31401,
  "buy_hold_sharpe": 2.16444,
  "hit_rate_top30pct_confidence": 0.60684,
  "hit_by_year": {
   "2012": 0.66038,
   "2013": 0.63462,
   "2014": 0.55769,
   "2015": 0.51923,
   "2016": 0.51923,
   "2017": 0.65385,
   "2018": 0.56604,
   "2019": 0.51923,
   "2020": 0.55769,
   "2021": 0.48077,
   "2022": 0.57692,
   "2023": 0.65385,
   "2024": 0.54717,
   "2025": 0.55769,
   "2026": 0.54167
  },
  "terciles": [
   {
    "name": "weakest third",
    "mean_week_pct": -0.07214,
    "up_share": 0.51538,
    "n": 260
   },
   {
    "name": "middle third",
    "mean_week_pct": 0.23976,
    "up_share": 0.58687,
    "n": 259
   },
   {
    "name": "strongest third",
    "mean_week_pct": 0.8637,
    "up_share": 0.68077,
    "n": 260
   }
  ],
  "cutoffs": [
   -0.12929,
   0.13397
  ],
  "per_feature": {
   "nfci_chg": {
    "ic_signed": 0.18717,
    "n": 986
   },
   "real10_chg5": {
    "ic_signed": 0.09902,
    "n": 986
   },
   "term_premium_chg5": {
    "ic_signed": 0.08599,
    "n": 986
   },
   "dxy_r5": {
    "ic_signed": 0.0188,
    "n": 988
   },
   "baa_spread_chg5": {
    "ic_signed": 0.0677,
    "n": 986
   },
   "claims_4wk_chg": {
    "ic_signed": 0.04401,
    "n": 988
   },
   "oil_r5": {
    "ic_signed": 0.06336,
    "n": 988
   }
  },
  "production": {
   "features": [
    "nfci_chg",
    "real10_chg5",
    "term_premium_chg5",
    "dxy_r5",
    "baa_spread_chg5",
    "claims_4wk_chg",
    "oil_r5"
   ],
   "signs": {
    "nfci_chg": -1,
    "real10_chg5": -1,
    "term_premium_chg5": -1,
    "dxy_r5": -1,
    "baa_spread_chg5": -1,
    "claims_4wk_chg": -1,
    "oil_r5": -1
   },
   "mean": {
    "nfci_chg": -0.00096,
    "real10_chg5": 0.07404,
    "term_premium_chg5": -0.00728,
    "dxy_r5": 0.00045,
    "baa_spread_chg5": -0.04665,
    "claims_4wk_chg": 0.04545,
    "oil_r5": 0.00213
   },
   "std": {
    "nfci_chg": 0.03541,
    "real10_chg5": 11.84998,
    "term_premium_chg5": 6.33678,
    "dxy_r5": 0.01055,
    "baa_spread_chg5": 8.86434,
    "claims_4wk_chg": 0.93263,
    "oil_r5": 0.05804
   },
   "cutoffs": [
    -0.12929,
    0.13397
   ]
  }
 }
}
```

## Tables

```
{
 "weekly_by_nfci_change": {
  "cutoffs": [
   -0.007,
   0.003
  ],
  "rows": [
   {
    "bucket": "low",
    "mean_pct": 0.78063,
    "up_share": 0.66967,
    "n": 333
   },
   {
    "bucket": "middle",
    "mean_pct": 0.33942,
    "up_share": 0.58721,
    "n": 344
   },
   {
    "bucket": "high",
    "mean_pct": -0.27165,
    "up_share": 0.47896,
    "n": 309
   }
  ]
 },
 "weekly_by_real_yield_change": {
  "cutoffs": [
   -4.0,
   4.0
  ],
  "rows": [
   {
    "bucket": "low",
    "mean_pct": 0.61012,
    "up_share": 0.61988,
    "n": 342
   },
   {
    "bucket": "middle",
    "mean_pct": 0.36064,
    "up_share": 0.57233,
    "n": 318
   },
   {
    "bucket": "high",
    "mean_pct": -0.09379,
    "up_share": 0.54908,
    "n": 326
   }
  ]
 },
 "weekly_by_term_premium_change": {
  "cutoffs": [
   -2.58667,
   2.31667
  ],
  "rows": [
   {
    "bucket": "low",
    "mean_pct": 0.60231,
    "up_share": 0.61398,
    "n": 329
   },
   {
    "bucket": "middle",
    "mean_pct": 0.20308,
    "up_share": 0.57012,
    "n": 328
   },
   {
    "bucket": "high",
    "mean_pct": 0.08511,
    "up_share": 0.55927,
    "n": 329
   }
  ]
 },
 "range_by_vix_term_structure": {
  "cutoffs": [
   0.8626,
   0.92637
  ],
  "rows": [
   {
    "bucket": "low",
    "mean_pct": 1.04449,
    "up_share": 1.0,
    "n": 1588
   },
   {
    "bucket": "middle",
    "mean_pct": 1.333,
    "up_share": 1.0,
    "n": 1587
   },
   {
    "bucket": "high",
    "mean_pct": 2.24341,
    "up_share": 1.0,
    "n": 1587
   }
  ]
 },
 "daily_by_fear_greed": {
  "cutoffs": [
   38.11429,
   57.09524
  ],
  "rows": [
   {
    "bucket": "low",
    "mean_pct": 0.07358,
    "up_share": 0.56137,
    "n": 497
   },
   {
    "bucket": "middle",
    "mean_pct": -0.00981,
    "up_share": 0.52227,
    "n": 494
   },
   {
    "bucket": "high",
    "mean_pct": -1e-05,
    "up_share": 0.52016,
    "n": 496
   }
  ]
 },
 "range_daily_pct_quantiles": {
  "0.25": 0.0086,
  "0.5": 0.01263,
  "0.75": 0.01883,
  "0.9": 0.02709
 }
}
```

## UNPRICED's rules of thumb

```
{
 "rally_while_2y_yield_rises_next_day": {
  "n": 1364,
  "mean_bp": 0.04999,
  "others_bp": 2.98194,
  "diff_t": -0.83572,
  "up_share": 0.53739
 },
 "nq_lagged_es_prior_day": {
  "n": 1082,
  "mean_bp": -1.571,
  "others_bp": 3.23387,
  "diff_t": -1.06694,
  "up_share": 0.51294
 },
 "semis_lagged_qqq_prior_day": {
  "n": 1252,
  "mean_bp": 0.31383,
  "others_bp": 2.79427,
  "diff_t": -0.60897,
  "up_share": 0.52955
 },
 "fear_greed_25_or_below": {
  "n": 203,
  "mean_bp": 15.65554,
  "others_bp": 1.54041,
  "diff_t": 1.06108,
  "up_share": 0.5665
 },
 "fear_greed_75_or_above": {
  "n": 80,
  "mean_bp": 6.09694,
  "others_bp": 2.07455,
  "diff_t": 0.45886,
  "up_share": 0.525
 },
 "vix_backwardation": {
  "n": 486,
  "mean_bp": 5.93051,
  "others_bp": 1.71155,
  "diff_t": 0.41593,
  "up_share": 0.51235
 },
 "vix_backwardation_range": {
  "n": 486,
  "mean_bp": 314.85345,
  "others_bp": 135.73962,
  "diff_t": 19.9717,
  "up_share": 1.0
 },
 "yields_down_and_stocks_down_prior_day": {
  "n": 505,
  "mean_bp": 11.22659,
  "others_bp": 1.06445,
  "diff_t": 1.49281,
  "up_share": 0.54851
 },
 "real_yield_above_2_5": {
  "n": 97,
  "mean_bp": -15.42721,
  "others_bp": 2.50745,
  "diff_t": -0.67997,
  "up_share": 0.48454
 },
 "month_end_last_2_days": {
  "n": 456,
  "mean_bp": 0.42981,
  "others_bp": 2.32346,
  "diff_t": -0.3595,
  "up_share": 0.5
 },
 "opex_day": {
  "n": 221,
  "mean_bp": -21.43798,
  "others_bp": 3.28972,
  "diff_t": -3.3274,
  "up_share": 0.42534
 },
 "opex_day_range": {
  "n": 221,
  "mean_bp": 147.16488,
  "others_bp": 154.35322,
  "diff_t": -0.97535,
  "up_share": 1.0
 },
 "gap_up_over_0_5pct": {
  "n": 838,
  "mean_bp": 4.49144,
  "others_bp": 1.64041,
  "diff_t": 0.56814,
  "up_share": 0.54535
 },
 "gap_down_over_0_5pct": {
  "n": 684,
  "mean_bp": -3.73629,
  "others_bp": 3.12811,
  "diff_t": -1.13609,
  "up_share": 0.51754
 },
 "above_200dma": {
  "n": 3814,
  "mean_bp": 0.52152,
  "others_bp": 8.66216,
  "diff_t": -1.32117,
  "up_share": 0.53592
 },
 "netliq_falling_20d": {
  "n": 2030,
  "mean_bp": 0.07354,
  "others_bp": 3.67918,
  "diff_t": -1.085,
  "up_share": 0.52266
 },
 "sofr_above_iorb": {
  "n": 401,
  "mean_bp": 2.48211,
  "others_bp": 2.11086,
  "diff_t": 0.06508,
  "up_share": 0.54115
 }
}
```