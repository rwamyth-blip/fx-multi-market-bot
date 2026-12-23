# Tuning Report (sample data)

Sample = synthetic random-walk EURUSD/AAPL/BTC, 120 bars each. Expectation: NO pattern should pass. If one passes here, it is a false positive by construction.

## Sweep (tweezer_tol_atr x doji_ratio x long_body_atr)

| tol | doji | long | signals | total PnL | p<0.05 & n>=10 |
|---|---|---|---|---|---|
| 0.02 | 0.05 | 0.3 | 227 | -0.2854 | - |
| 0.02 | 0.05 | 0.5 | 220 | -0.2584 | - |
| 0.02 | 0.05 | 0.7 | 213 | -0.2512 | - |
| 0.02 | 0.1 | 0.3 | 225 | -0.3178 | - |
| 0.02 | 0.1 | 0.5 | 218 | -0.2909 | - |
| 0.02 | 0.1 | 0.7 | 211 | -0.2836 | - |
| 0.02 | 0.15 | 0.3 | 223 | -0.2829 | - |
| 0.02 | 0.15 | 0.5 | 216 | -0.2559 | - |
| 0.02 | 0.15 | 0.7 | 209 | -0.2486 | - |
| 0.05 | 0.05 | 0.3 | 257 | -0.3588 | - |
| 0.05 | 0.05 | 0.5 | 248 | -0.2946 | - |
| 0.05 | 0.05 | 0.7 | 240 | -0.3002 | - |
| 0.05 | 0.1 | 0.3 | 255 | -0.3913 | - |
| 0.05 | 0.1 | 0.5 | 246 | -0.3271 | - |
| 0.05 | 0.1 | 0.7 | 238 | -0.3327 | - |
| 0.05 | 0.15 | 0.3 | 253 | -0.3563 | - |
| 0.05 | 0.15 | 0.5 | 244 | -0.2921 | - |
| 0.05 | 0.15 | 0.7 | 236 | -0.2977 | - |
| 0.1 | 0.05 | 0.3 | 300 | -0.4073 | - |
| 0.1 | 0.05 | 0.5 | 287 | -0.3681 | - |
| 0.1 | 0.05 | 0.7 | 278 | -0.418 | - |
| 0.1 | 0.1 | 0.3 | 298 | -0.4397 | - |
| 0.1 | 0.1 | 0.5 | 285 | -0.4005 | - |
| 0.1 | 0.1 | 0.7 | 276 | -0.4505 | - |
| 0.1 | 0.15 | 0.3 | 296 | -0.4047 | - |
| 0.1 | 0.15 | 0.5 | 283 | -0.3655 | - |
| 0.1 | 0.15 | 0.7 | 274 | -0.4155 | - |
| 0.2 | 0.05 | 0.3 | 358 | -0.3765 | - |
| 0.2 | 0.05 | 0.5 | 342 | -0.3133 | - |
| 0.2 | 0.05 | 0.7 | 329 | -0.4136 | - |
| 0.2 | 0.1 | 0.3 | 356 | -0.4089 | - |
| 0.2 | 0.1 | 0.5 | 340 | -0.3457 | - |
| 0.2 | 0.1 | 0.7 | 327 | -0.4461 | - |
| 0.2 | 0.15 | 0.3 | 354 | -0.374 | - |
| 0.2 | 0.15 | 0.5 | 338 | -0.3107 | - |
| 0.2 | 0.15 | 0.7 | 325 | -0.4111 | - |

## Per-pattern at default (tol=0.05, doji=0.10, long=0.5), hold=5, next_open, commission+slippage, 2000 null trials

| pattern | n | win_rate | PnL | Sharpe | p-value |
|---|---|---|---|---|---|
| marubozu_bear | 8 | 0.62 | +0.0547 | +6.87 | 0.144 |
| inverted_hammer | 5 | 0.80 | +0.0139 | +2.58 | 0.250 |
| counterattack_bull | 3 | 0.33 | +0.0120 | +6.09 | 0.291 |
| counterattack_bear | 3 | 0.67 | +0.0127 | +9.64 | 0.337 |
| hanging_man | 6 | 0.50 | +0.0005 | +0.09 | 0.482 |
| bullish_engulfing | 40 | 0.45 | -0.0491 | -1.21 | 0.507 |
| bearish_engulfing | 53 | 0.47 | -0.0150 | -0.27 | 0.520 |
| dragonfly_doji | 1 | 0.00 | -0.0027 | -42578389451.57 | 0.567 |
| hammer | 2 | 0.00 | -0.0091 | -19.81 | 0.579 |
| tweezer_bottom | 21 | 0.43 | -0.0478 | -2.15 | 0.631 |
| tweezer_top | 20 | 0.45 | -0.0313 | -1.42 | 0.669 |
| belt_hold_bear | 13 | 0.46 | -0.0277 | -2.15 | 0.682 |
| three_outside_up | 23 | 0.39 | -0.0601 | -3.27 | 0.698 |
| shooting_star | 5 | 0.20 | -0.0228 | -8.95 | 0.707 |
| belt_hold_bull | 18 | 0.39 | -0.0766 | -5.04 | 0.758 |
| marubozu_bull | 1 | 0.00 | -0.0146 | -232213720224.48 | 0.762 |
| three_outside_down | 24 | 0.42 | -0.0641 | -2.37 | 0.773 |

Patterns tested: 17. Bonferroni alpha = 0.0029. Uncorrected p<0.05 expected by chance alone: ~0.9 patterns.

Decision: keep tweezer_tol_atr=0.05 (halves tweezer noise vs 0.10 without killing count), doji=0.10, long_body_atr=0.5. Do NOT tune further on this sample - that is overfitting to noise. Re-run on real OHLCV with n>=30 per pattern.
