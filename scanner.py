#!/usr/bin/env python3
"""Scan NSE symbols for the 19 notebook patterns and emit signals.json.

  python3 signals/scanner.py --symbols RELIANCE.NS TCS.NS --interval 1d --period 1y
  python3 signals/scanner.py --symbols-file watchlist.txt --min-confluence 3
  python3 signals/scanner.py --fixture          # offline, no network

The pre-screen reproduces the parts of p29/p30 that are computable from OHLCV:
trend from the 50/200 EMA, the 1 million+ volume floor, and the daily/annual
volatility bands. Delivery % (NSE) and volume shockers (Trendlyne) are not
computable from Yahoo data and are reported as manual steps instead.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import statistics
import sys
from dataclasses import asdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import Bar, PATTERNS, scan, ema  # noqa: E402

MIN_AVG_VOLUME = 1_000_000          # p30
DAILY_VOL_BAND = (2.5, 3.5)         # p30, intraday
ANNUAL_VOL_BAND = (30.0, 35.0)      # p30, swing
TRADING_DAYS = 252


def fetch(symbol: str, period: str, interval: str):
    import yfinance as yf
    h = yf.Ticker(symbol).history(period=period, interval=interval,
                                  auto_adjust=False)
    if h is None or h.empty:
        raise RuntimeError("empty history")
    bars = []
    for ts, row in h.iterrows():
        bars.append(Bar(str(ts).replace("T", " ")[:16],
                        float(row["Open"]), float(row["High"]),
                        float(row["Low"]), float(row["Close"]),
                        float(row.get("Volume") or 0.0)))
    return bars


def fixture_bars():
    """Offline series that end on a textbook pattern, so the whole pipeline is
    exercisable without network."""
    from tests import base_down, base_up, FIXTURES
    day0 = dt.date(2026, 1, 1)

    def stamp(bars):
        return [Bar((day0 + dt.timedelta(days=j)).isoformat() if b.t == "x"
                    else b.t, b.o, b.h, b.l, b.c, b.v)
                for j, b in enumerate(bars)]

    return {
        "FIXTURE-DEMAND": stamp(base_down() + FIXTURES["hammer"][1]),
        "FIXTURE-SUPPLY": stamp(base_up() + FIXTURES["shooting_star"][1]),
        "FIXTURE-ENGULF": stamp(base_down() + FIXTURES["bull_engulfing"][1]),
    }


def volatility(closes):
    rets = [(closes[j] / closes[j - 1] - 1) * 100 for j in range(1, len(closes))]
    if len(rets) < 20:
        return None, None
    d = statistics.pstdev(rets[-20:])
    return d, d * (TRADING_DAYS ** 0.5)


def prescreen(bars):
    """Return (accepted, tags, rejects) for one symbol's bar series."""
    closes = [b.c for b in bars]
    e50 = ema(closes, 50)
    e200 = ema(closes, 200)
    rejects, tags = [], []
    if len(bars) < 60:
        rejects.append(f"only {len(bars)} bars")
        return False, tags, rejects
    if e50 is None:
        tags.append("ema50=n/a")
    else:
        tags.append("above50" if closes[-1] > e50 else "below50")
    if e200 is None:
        tags.append("ema200=n/a (needs 200 bars)")
    else:
        tags.append("above200" if closes[-1] > e200 else "below200")
    if len(closes) >= 200 and not (closes[-1] > e50 > e200):
        tags.append("p23 not bullish trend")
    vols = [b.v for b in bars][-20:]
    avg = sum(vols) / len(vols) if vols else 0
    if avg and avg < MIN_AVG_VOLUME:
        rejects.append(f"avg volume {avg:,.0f} < {MIN_AVG_VOLUME:,}")
    d, an = volatility(closes)
    if d is not None:
        tags.append(f"dayVol{d:.1f}%")
        if not (DAILY_VOL_BAND[0] <= d <= DAILY_VOL_BAND[1]):
            tags.append("outside intraday vol band")
    if an is not None:
        tags.append(f"annVol{an:.0f}%")
        if not (ANNUAL_VOL_BAND[0] <= an <= ANNUAL_VOL_BAND[1]):
            tags.append("outside swing vol band")
    return not rejects, tags, rejects


def run(args):
    if args.fixture:
        series = fixture_bars()
    else:
        symbols = list(args.symbols or [])
        if args.symbols_file:
            with open(args.symbols_file) as f:
                symbols += [ln.strip() for ln in f
                            if ln.strip() and not ln.startswith("#")]
        if not symbols:
            print("no symbols: pass --symbols, --symbols-file, or --fixture",
                  file=sys.stderr)
            return 2
        series = {}
        for s in symbols:
            try:
                series[s] = fetch(s, args.period, args.interval)
            except Exception as e:
                print(f"  {s:16s} FETCH FAILED {type(e).__name__}: {e}",
                      file=sys.stderr)

    all_signals, universe = [], {"accepted": [], "rejected": []}
    for sym, bars in series.items():
        ok, tags, rejects = prescreen(bars)
        rec = {"symbol": sym, "bars": len(bars), "last": bars[-1].t,
               "close": round(bars[-1].c, 2), "tags": tags}
        (universe["accepted"] if ok else universe["rejected"]).append(
            {**rec, "rejects": rejects})
        if not ok and args.strict_screen:
            continue
        for s in scan(bars, sym, args.interval, lookback=args.lookback):
            if s.confluence["score"] >= args.min_confluence:
                all_signals.append(s)

    payload = {
        "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "interval": args.interval,
        "period": args.period,
        "manual_steps": [
            "p29 delivery %: NSE -> stock delivery data, want above 50% and rising",
            "p29/p30 volume shockers and high-delivery list: Trendlyne, Nifty 500",
            "p27 fundamentals: Screener.com (market cap, PE, ROCE, ROE, dividend)",
        ],
        "universe": universe,
        "patterns": [p.key for p in PATTERNS],
        "signals": [asdict(s) for s in all_signals],
    }
    with open(args.out, "w") as f:
        json.dump(payload, f, indent=2)

    print(f"{len(universe['accepted'])} passed screen, "
          f"{len(universe['rejected'])} rejected, "
          f"{len(all_signals)} signals -> {args.out}")
    for s in sorted(all_signals, key=lambda x: -x.confluence["score"]):
        p = s.plan
        print(f"  {s.symbol:16s} {s.bar_time}  {s.name:22s} {p['direction']:5s} "
              f"entry {p['entry']:>9}  stop {p['stop']:>9}  tgt {p['target']:>9}  "
              f"rr {p['rr']:>4}  conf {s.confluence['score']}/{s.confluence['of']}"
              f"{'  [sub-1:2]' if not p['meets_min_rr'] else ''}")
    for r in universe["rejected"]:
        print(f"  rejected {r['symbol']:16s} {', '.join(r['rejects'])}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--symbols", nargs="*")
    ap.add_argument("--symbols-file")
    ap.add_argument("--interval", default="1d")
    ap.add_argument("--period", default="2y")
    ap.add_argument("--lookback", type=int, default=3,
                    help="how many recent bars to evaluate")
    ap.add_argument("--min-confluence", type=int, default=0)
    ap.add_argument("--strict-screen", action="store_true",
                    help="skip symbols that fail the p29/p30 pre-screen")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(
        os.path.abspath(__file__)), "signals.json"))
    ap.add_argument("--fixture", action="store_true", help="offline demo data")
    return run(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())
