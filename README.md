# Notes Basic — Signals

A pattern-signal engine built from a handwritten technical-analysis notebook
(36 pages, Hinglish, dated 16/02/2026). It encodes **19 candlestick patterns** as
executable detectors, each citing the page it came from, and turns a detection
into a full trade plan: trigger, entry, stop, target, R:R and quantity.

Detection is rule-based, not statistical. Nothing here predicts anything, and
it has only been backtested on crypto so far, where nothing cleared the bar — see [Caveats](#caveats).

## What's here

| File | What it does |
|---|---|
| `engine.py` | The 19 detectors, zone/trend/RSI/volume context, trade-plan resolution, position sizing |
| `tests.py` | Synthetic-bar verification of every pattern — 168 checks |
| `backtest.py` | Walk-forward paper backtest per pattern against a paired coin-flip control, held to the 30-trade / CI / control / deflated-Sharpe bar |
| `test_backtest.py` | Fills, control pairing, no-lookahead and verdict checks for the backtest |
| `BACKTEST.md` | The first results (BTC/ETH daily, no pattern clears the bar) |
| `scanner.py` | Fetches NSE data and emits signals as JSON |
| `build.py` | Runs the tests, then generates `studio.html` |
| `studio.html` | One self-contained file: signals, rulebook, Pine source. The committed copy is built from `--fixture`, so it opens with no setup |
| `dashboard.html` | Standalone signals view for `signals.json` |
| `rulebook.md` | *generated* from the registry, so docs can't drift from code |
| `notes_signals.pine` | TradingView Pine v6 port of the same 19 patterns |

## Quick start

```bash
python3 tests.py                                 # 168 checks, must be 0 failures

python3 scanner.py --fixture                     # offline demo, no network
python3 scanner.py --symbols RELIANCE.NS INFY.NS --period 2y
python3 scanner.py --symbols-file watchlist.txt --min-confluence 3

python3 build.py --fixture                       # regenerate rulebook + studio.html
python3 build.py --symbols-file watchlist.txt    # live scan, then rebuild
```

Requires Python 3.10+ and, for live data only, `yfinance`. `pandas` and `numpy`
are pulled in by yfinance; the engine itself uses neither.

## The framework

Every signal follows the notebook's confluence sequence (p15):

```
trend direction  →  support/resistance zone  →  confirmation candle  →  indicators  →  entry
```

Zones are clustered swing pivots, not drawn by hand (p1/p6). The trend gate is
the 50/200 EMA rule (p23). Volume compares the signal bar to its own 20-bar
average (p16). Any plan that doesn't offer at least 1:2 is reported but flagged
as not tradeable (p25).

The full per-pattern spec — trigger, entry, stop, target, confirmation
requirement, allowed timeframes — is in [rulebook.md](rulebook.md).

## Caveats

- **Backtested on crypto only.** `backtest.py` now answers whether the rules make
  money. On BTC/ETH daily 2017-2026 no pattern clears the bar (see BACKTEST.md);
  on NSE stocks, the market the notebook was written for, it's still unanswered.
- **Thresholds marked `DERIVED` in `engine.py` are mine, not the notebook's.**
  The writer says "big body" and "almost the same"; a number was needed to
  execute. Those constants are the first thing to tune against real charts.
- **The Pine port is unverified.** It was never compiled — there is no Pine
  toolchain outside TradingView. Expect to fix syntax on first load.
- **Entry prices are triggers, not fills.** No slippage, gap-through, brokerage
  or liquidity modelling.
- **Two screens are manual.** Delivery % (NSE) and volume shockers (Trendlyne)
  from p29/p30 aren't computable from OHLCV, so `scanner.py` reports them as
  remaining steps rather than faking them.
- The source notebook contains a few internal contradictions and slips (a
  stop-loss written above entry, a duplicated volume-rule label). Those are
  documented in the translation rather than silently corrected; where a literal
  reading would mis-execute, the code uses the conventional reading and says so.

Not investment advice.
