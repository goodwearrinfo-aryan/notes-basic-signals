#!/usr/bin/env python3
"""Walk-forward paper backtest of the 19 notebook patterns, against a control.

The README is plain that nothing here was backtested. This answers the open
question honestly, pattern by pattern, in dollars:

  * No lookahead. At bar i the engine sees bars[:i+1] only, exactly as a live
    scan would, and an order can fill no earlier than the next bar.
  * Realistic fills. A breakout entry that the next bar opens beyond fills at
    the open (worse), a stop that the market gaps through fills at the open
    (worse), a target never fills better than the target, and when one bar
    touches both stop and target the stop counts first.
  * Costs on both sides, and a time cap so no trade is left open forever.
  * One open trade per pattern at a time, so trades don't overlap and
    double-count the same move.
  * A paired control. Every trade gets a twin entered at the same price and
    time, with the same stop and target distances, in a coin-flip direction
    (seeded). If a pattern doesn't beat the twin, its "edge" is the geometry,
    not the candle.

Each pattern is then held to the four-part bar: at least 30 closed trades, a
bootstrap 95% CI of mean $ per trade above 0, a higher mean than its control,
and a deflated Sharpe above 0 counting all 19 patterns as trials (the best of 19
noisy patterns looks good by luck alone). Win rate is not reported.

Paper research only: it reads OHLCV and writes nothing but its report.

  python3 backtest.py --csv RELIANCE.csv            # columns Date,Open,High,Low,Close,Volume
  python3 backtest.py --symbols RELIANCE.NS --period 5y    # needs yfinance
  python3 backtest.py --fixture                     # offline smoke run
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import PATTERNS, load_csv, scan  # noqa: E402

NOTIONAL = 1_000.0
COST_BPS = 10.0        # per side; NSE delivery brokerage + STT is in this range
ENTRY_WINDOW = 3       # bars a breakout order stays live
MAX_HOLD = 20          # bars before a time exit at the close
WARMUP = 200           # the 200 EMA trend gate needs this much history
MIN_EXITS = 30
SEED = 7
_NORMAL = statistics.NormalDist()
EULER_GAMMA = 0.5772156649015329


# --------------------------------------------------------------------------- #
# fills                                                                       #
# --------------------------------------------------------------------------- #

def entry_fill(plan, bars, i, window=ENTRY_WINDOW):
    """(fill_index, fill_price) for the signal at bar i, or None if never triggered."""
    long = plan["direction"] == "long"
    entry = plan["entry"]
    if plan["entry_ref"] == "close":
        return (i, bars[i].c) if i + 1 < len(bars) else None
    for j in range(i + 1, min(i + 1 + window, len(bars))):
        b = bars[j]
        if long and b.h >= entry:
            return j, max(b.o, entry)
        if not long and b.l <= entry:
            return j, min(b.o, entry)
    return None


def manage(direction, entry_px, stop, target, bars, start, max_hold=MAX_HOLD,
           fill_bar_stop=False):
    """Walk bars after the fill. Returns (exit_index, exit_price, reason).

    ``fill_bar_stop``: for an intrabar breakout fill, the order of prices inside
    the fill bar is unknown, so if that bar also reaches the stop it is taken
    as stopped out. Its target is not credited on the fill bar.
    """
    long = direction == "long"
    if fill_bar_stop:
        b = bars[start]
        if (b.l <= stop) if long else (b.h >= stop):
            return start, stop, "stop"
    first = start + 1
    last = min(start + max_hold, len(bars) - 1)
    for j in range(first, last + 1):
        b = bars[j]
        hit_stop = b.l <= stop if long else b.h >= stop
        hit_target = b.h >= target if long else b.l <= target
        if hit_stop:
            return j, (min(b.o, stop) if long else max(b.o, stop)), "stop"
        if hit_target:
            return j, target, "target"
    if last < first:
        return None
    return last, bars[last].c, "time"


def pnl_usd(direction, entry_px, exit_px, cost_bps=COST_BPS, notional=NOTIONAL):
    sign = 1 if direction == "long" else -1
    move = (exit_px / entry_px - 1.0) * sign
    return notional * move - 2 * notional * cost_bps / 10_000.0


# --------------------------------------------------------------------------- #
# walk-forward                                                                #
# --------------------------------------------------------------------------- #

def run(bars, symbol="?", timeframe="Daily", only_tradeable=True, seed=SEED,
        cost_bps=COST_BPS, max_hold=MAX_HOLD, warmup=WARMUP):
    """Trades per pattern: {key: {"strat": [...], "control": [...]}}."""
    rng = random.Random(f"{seed}:{symbol}")
    out = {p.key: {"strat": [], "control": []} for p in PATTERNS}
    busy_until = {p.key: -1 for p in PATTERNS}
    for i in range(max(warmup, 60), len(bars) - 1):
        for sig in scan(bars[:i + 1], symbol=symbol, timeframe=timeframe, lookback=1):
            if i <= busy_until[sig.key]:
                continue
            plan = sig.plan
            if only_tradeable and not plan["meets_min_rr"]:
                continue
            if plan["risk"] <= 0:
                continue
            fill = entry_fill(plan, bars, i)
            if not fill:
                continue
            j, px = fill
            long = plan["direction"] == "long"
            stop_d = abs(px - plan["stop"])
            tgt_d = abs(plan["target"] - px)
            if stop_d <= 0 or tgt_d <= 0:
                continue
            stop = px - stop_d if long else px + stop_d
            target = px + tgt_d if long else px - tgt_d
            intrabar = plan["entry_ref"] != "close"
            done = manage(plan["direction"], px, stop, target, bars, j, max_hold, intrabar)
            if not done:
                continue
            k, exit_px, why = done
            out[sig.key]["strat"].append({
                "t": sig.bar_time, "dir": plan["direction"], "entry": px,
                "exit": exit_px, "reason": why,
                "pnl": round(pnl_usd(plan["direction"], px, exit_px, cost_bps), 4)})
            # Paired control: same entry, same distances, coin-flip side.
            cdir = rng.choice(["long", "short"])
            cstop = px - stop_d if cdir == "long" else px + stop_d
            ctgt = px + tgt_d if cdir == "long" else px - tgt_d
            cdone = manage(cdir, px, cstop, ctgt, bars, j, max_hold, intrabar)
            if cdone:
                out[sig.key]["control"].append({
                    "dir": cdir, "pnl": round(pnl_usd(cdir, px, cdone[1], cost_bps), 4)})
            busy_until[sig.key] = k
    return out


# --------------------------------------------------------------------------- #
# the edge bar                                                                #
# --------------------------------------------------------------------------- #

def _boot_ci(values, resamples=5000, seed=SEED):
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(resamples))
    return means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]


def _sharpe(values):
    if len(values) < 2:
        return None
    sd = statistics.stdev(values)
    return None if sd == 0 else statistics.mean(values) / sd


def expected_max_sharpe(trials, n):
    """Best per-trade Sharpe expected from `trials` skill-less patterns."""
    if trials <= 1:
        return 0.0
    v = 1.0 / max(n - 1, 1)
    z1 = _NORMAL.inv_cdf(1 - 1 / trials)
    z2 = _NORMAL.inv_cdf(1 - 1 / (trials * math.e))
    return math.sqrt(v) * ((1 - EULER_GAMMA) * z1 + EULER_GAMMA * z2)


def verdict(strat, control, trials):
    pnl = [t["pnl"] for t in strat]
    ctrl = [t["pnl"] for t in control]
    n = len(pnl)
    row = {"trades": n, "total_usd": round(sum(pnl), 2),
           "mean_usd": round(statistics.mean(pnl), 3) if pnl else None,
           "control_mean_usd": round(statistics.mean(ctrl), 3) if ctrl else None}
    if n < MIN_EXITS:
        row["verdict"] = "insufficient_data"
        row["why"] = f"{n} trades, below {MIN_EXITS}"
        return row
    lo, hi = _boot_ci(pnl)
    row["ci95_usd"] = [round(lo, 3), round(hi, 3)]
    sr = _sharpe(pnl)
    sr0 = expected_max_sharpe(trials, n)
    row["deflated_sharpe"] = None if sr is None else round(sr - sr0, 4)
    fails = []
    if lo <= 0:
        fails.append("CI reaches 0")
    if not ctrl or statistics.mean(pnl) <= statistics.mean(ctrl):
        fails.append("doesn't beat control")
    if sr is None or sr - sr0 <= 0:
        fails.append(f"deflated Sharpe not above 0 across {trials} patterns")
    row["verdict"] = "edge" if not fails else "no_edge"
    row["why"] = "; ".join(fails) or "clears all four"
    return row


def summarize(results):
    merged = {p.key: {"strat": [], "control": []} for p in PATTERNS}
    for per_symbol in results:
        for key, books in per_symbol.items():
            merged[key]["strat"] += books["strat"]
            merged[key]["control"] += books["control"]
    trials = len(PATTERNS)
    return {key: verdict(b["strat"], b["control"], trials) for key, b in merged.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", nargs="*", default=[])
    ap.add_argument("--symbols", nargs="*", default=[])
    ap.add_argument("--period", default="5y")
    ap.add_argument("--interval", default="1d")
    ap.add_argument("--fixture", action="store_true")
    ap.add_argument("--cost-bps", type=float, default=COST_BPS)
    ap.add_argument("--max-hold", type=int, default=MAX_HOLD)
    ap.add_argument("--include-low-rr", action="store_true",
                    help="also trade plans under the notebook's 1:2 minimum")
    args = ap.parse_args(argv)

    series = {}
    for path in args.csv:
        series[os.path.basename(path)] = load_csv(path)
    if args.symbols:
        from scanner import fetch
        for s in args.symbols:
            series[s] = fetch(s, args.period, args.interval)
    warmup = WARMUP
    if args.fixture:
        from scanner import fixture_bars
        series.update(fixture_bars())
        warmup = 60
    if not series:
        ap.error("pass --csv, --symbols or --fixture")

    results = [run(bars, sym, only_tradeable=not args.include_low_rr,
                   cost_bps=args.cost_bps, max_hold=args.max_hold, warmup=warmup)
               for sym, bars in series.items()]
    table = summarize(results)
    print(json.dumps({"symbols": list(series), "cost_bps_per_side": args.cost_bps,
                      "patterns": table}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
