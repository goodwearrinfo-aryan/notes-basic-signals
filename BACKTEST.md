# Backtest results

This is the first honest run of `backtest.py`, on 2026-12-25. It uses daily bars resampled from
Binance 15-minute data for BTCUSDT and ETHUSDT, from 2017-08-17 to 2026-06-06
(3,216 days each). Each trade is $1,000 with 10 bps per side and a 20-bar time cap, and only
plans that meet the notebook's 1:2 minimum are traded.

**Result: no pattern is an edge.** No pattern clears the four-part bar: 30+
trades, a bootstrap CI above $0, beating its paired control, and a deflated Sharpe above
0 across 19 patterns. The busiest patterns lose money: doji lost $2,675 over 140
trades, and spinning top lost $2,375 over 224. The best-looking one is hammer, at +$15.33
per trade over 48 trades against a control at -$12.96. Its CI still
reaches $0, and it doesn't survive the deflation for having tried 19 patterns.

**Caveat: these are crypto pairs, not the NSE stocks the notebook was written
for.** This run only shows that the harness works end to end and that the patterns
don't carry over to crypto. The NSE question is still open. To answer it, run
`python3 backtest.py --symbols RELIANCE.NS INFY.NS ... --period 10y` on a
machine that has `yfinance`.

| pattern | trades | total $ | mean $/trade | control mean $ | 95% CI $/trade | verdict |
|---|---:|---:|---:|---:|---|---|
| hammer | 48 | +736.01 | +15.33 | -12.96 | -12.01 to +43.82 | no_edge |
| inverted_hammer | 22 | -96.38 | -4.38 | +2.59 |  | insufficient_data |
| hanging_man | 42 | +333.92 | +7.95 | +12.13 | -9.70 to +26.35 | no_edge |
| shooting_star | 29 | -672.56 | -23.19 | +8.42 |  | insufficient_data |
| dragonfly_doji | 26 | -28.11 | -1.08 | +26.03 |  | insufficient_data |
| gravestone_doji | 13 | -199.19 | -15.32 | +23.66 |  | insufficient_data |
| doji | 140 | -2674.62 | -19.10 | -14.07 | -30.40 to -7.79 | no_edge |
| spinning_top | 224 | -2374.55 | -10.60 | -3.47 | -18.90 to -2.09 | no_edge |
| marubozu | 4 | -72.50 | -18.12 | -58.72 |  | insufficient_data |
| bull_engulfing | 69 | +246.72 | +3.58 | -3.92 | -14.22 to +21.97 | no_edge |
| bear_engulfing | 74 | +668.77 | +9.04 | -1.32 | -7.71 to +26.26 | no_edge |
| bull_harami | 0 | +0.00 |  |  |  | insufficient_data |
| bear_harami | 0 | +0.00 |  |  |  | insufficient_data |
| piercing | 3 | -198.30 | -66.10 | +11.82 |  | insufficient_data |
| dark_cloud | 10 | -115.44 | -11.54 | -7.40 |  | insufficient_data |
| tweezer_top | 140 | -540.06 | -3.86 | -2.46 | -12.14 to +4.98 | no_edge |
| tweezer_bottom | 125 | -652.17 | -5.22 | -4.71 | -14.58 to +5.16 | no_edge |
| morning_star | 5 | +69.44 | +13.89 | -67.74 |  | insufficient_data |
| evening_star | 8 | +71.52 | +8.94 | +7.38 |  | insufficient_data |
