#!/usr/bin/env python3
"""Synthetic-bar verification for every pattern in engine.PATTERNS.

Each pattern gets a textbook fixture. The base series is built the way the
notebook describes a real setup (p1/p6): a zone is established by two early
touches, price rallies away, then makes a sustained move back into it — so the
zone and the trend precondition are both genuinely present.

Checks per pattern:
  1. it fires on its own fixture
  2. every signal on that fixture agrees in direction with the pattern
  3. the resolved trade plan is internally consistent (long entry > stop, etc.)
  4. it does not fire as its own mirror-image pattern
Plus a table of near-miss bars that look right but break exactly one rule.

Run:  python3 signals/tests.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import Bar, PATTERNS, BY_KEY, build_ctx, scan  # noqa: E402

WICK = 0.10
VOL = 1_000_000


def B(o, h, l, c, v=VOL):
    return Bar("x", o, h, l, c, v)


def from_closes(closes):
    out, prev = [], closes[0]
    for x in closes:
        out.append(B(prev, max(prev, x) + WICK, min(prev, x) - WICK, x))
        prev = x
    return out


def base_down():
    """Demand established at ~100 by two early touches, then a decline back into it."""
    closes = [106.0, 104.0, 102.0, 100.0, 101.5,
              103.0, 100.1, 103.5, 101.0, 100.2,
              103.0, 107.0, 111.0, 115.0, 119.0, 122.0]
    x = 122.0
    for k in range(46):
        x -= 0.45
        closes.append(round(x + (0.6 if k % 2 else 0.0), 2))
    closes += [101.2, 100.4, 101.0, 100.6]
    return from_closes(closes)


def base_up():
    """Supply established at ~129.4 by two early touches, then a rally back into it."""
    closes = [124.0, 126.0, 128.0, 129.5, 128.0,
              126.5, 129.4, 126.0, 128.5, 129.3,
              126.5, 122.5, 118.5, 114.5, 110.5, 107.5]
    x = 107.5
    for k in range(46):
        x += 0.45
        closes.append(round(x - (0.6 if k % 2 else 0.0), 2))
    closes += [128.3, 129.1, 128.5, 128.9]
    return from_closes(closes)


BASES = {"down": base_down, "up": base_up}

# key -> (base, [pattern bars])
FIXTURES = {
    "hammer": ("down", [B(100.0, 100.7, 98.2, 100.6)]),
    "inverted_hammer": ("down", [B(99.9, 102.3, 99.8, 100.5)]),
    "hanging_man": ("up", [B(129.0, 129.6, 127.0, 129.5)]),
    "shooting_star": ("up", [B(128.8, 131.4, 128.7, 129.6)]),
    "dragonfly_doji": ("down", [B(100.4, 100.55, 98.5, 100.5)]),
    "gravestone_doji": ("up", [B(129.5, 131.5, 129.45, 129.55)]),
    "doji": ("down", [B(100.4, 101.2, 99.7, 100.5)]),
    "spinning_top": ("down", [B(100.0, 100.9, 99.4, 100.3)]),
    "marubozu": ("down", [B(99.9, 102.55, 99.85, 102.5)]),
    "bull_engulfing": ("down", [B(101.6, 101.8, 100.4, 100.5),
                                B(100.3, 101.9, 100.2, 101.8)]),
    "bear_engulfing": ("up", [B(128.4, 129.9, 128.2, 129.7),
                              B(129.9, 130.6, 128.3, 128.4)]),
    "bull_harami": ("down", [B(102.0, 102.2, 100.0, 100.4),
                             B(100.5, 101.1, 100.4, 101.0)]),
    "bear_harami": ("up", [B(127.6, 130.2, 127.4, 130.0),
                           B(129.8, 130.0, 129.0, 129.1)]),
    "piercing": ("down", [B(101.0, 101.2, 98.9, 99.0),
                          B(98.6, 100.4, 98.4, 100.3)]),
    "dark_cloud": ("up", [B(127.6, 129.8, 127.4, 129.6),
                          B(130.0, 130.2, 128.3, 128.4)]),
    "tweezer_top": ("up", [B(128.4, 130.2, 128.3, 129.6),
                           B(129.7, 130.25, 128.5, 128.6)]),
    "tweezer_bottom": ("down", [B(100.4, 100.5, 98.6, 98.7),
                                B(98.8, 100.0, 98.65, 100.0)]),
    "morning_star": ("down", [B(101.5, 101.7, 99.4, 99.5),
                              B(99.3, 99.7, 99.0, 99.5),
                              B(99.8, 101.7, 99.7, 101.6)]),
    "evening_star": ("up", [B(127.6, 130.0, 127.4, 129.8),
                            B(130.0, 130.4, 129.7, 130.1),
                            B(129.8, 130.0, 127.7, 127.8)]),
}

# (label, base, bars, key that must NOT fire)
NEAR_MISS = [
    ("hammer body wider than 1/3 of range (p9)", "down",
     [B(100.0, 100.9, 99.6, 100.6)], "hammer"),
    ("engulfing body does not cover (p14)", "down",
     [B(101.6, 101.8, 100.4, 100.5), B(100.4, 101.3, 100.3, 101.2)],
     "bull_engulfing"),
    ("piercing recovers only 30% of the body (p18)", "down",
     [B(101.0, 101.2, 98.9, 99.0), B(98.6, 99.6, 98.4, 99.6)], "piercing"),
    ("tweezer highs 0.6 ATR apart (p20)", "up",
     [B(128.4, 130.2, 128.3, 129.6), B(129.7, 131.0, 128.5, 128.6)],
     "tweezer_top"),
    ("harami small bar breaks the parent body (p17)", "down",
     [B(102.0, 102.2, 100.0, 100.4), B(100.5, 102.6, 100.4, 102.5)],
     "bull_harami"),
    ("marubozu with real wicks (p13)", "down",
     [B(99.9, 103.4, 99.0, 102.5)], "marubozu"),
    ("morning star third candle below the midpoint (p36)", "down",
     [B(101.5, 101.7, 99.4, 99.5), B(99.3, 99.7, 99.0, 99.5),
      B(99.8, 100.6, 99.7, 100.4)], "morning_star"),
    ("shooting star shape after a decline, not a rally (p11)", "down",
     [B(100.4, 102.8, 100.3, 100.9)], "shooting_star"),
    ("spinning top with one-sided wicks (p12)", "down",
     [B(100.0, 101.4, 99.9, 100.3)], "spinning_top"),
    ("doji printed on a quiet, narrow bar (p2)", "down",
     [B(100.45, 100.55, 100.35, 100.5)], "doji"),
]

MIRROR = {"hammer": "hanging_man", "hanging_man": "hammer",
          "inverted_hammer": "shooting_star",
          "shooting_star": "inverted_hammer",
          "dragonfly_doji": "gravestone_doji",
          "gravestone_doji": "dragonfly_doji",
          "bull_engulfing": "bear_engulfing",
          "bear_engulfing": "bull_engulfing",
          "bull_harami": "bear_harami", "bear_harami": "bull_harami",
          "piercing": "dark_cloud", "dark_cloud": "piercing",
          "tweezer_top": "tweezer_bottom",
          "tweezer_bottom": "tweezer_top",
          "morning_star": "evening_star", "evening_star": "morning_star"}


def keys(bars):
    return {s.key: s for s in scan(bars, "TEST", "Daily", lookback=1)}


def run():
    fails, checks = [], 0

    def ok(cond, msg):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append(msg)

    ok(len(base_down()) >= 61, "base_down too short to scan")
    ok(len(base_up()) >= 61, "base_up too short to scan")
    d, u = base_down(), base_up()
    cd, cu = build_ctx(d, len(d) - 1), build_ctx(u, len(u) - 1)
    ok(cd.support is not None, "base_down establishes no demand zone")
    ok(cd.down_move(), "base_down is not a down move")
    ok(not cd.up_move(), "base_down also reads as an up move")
    ok(cu.resistance is not None, "base_up establishes no supply zone")
    ok(cu.up_move(), "base_up is not an up move")
    ok(not cu.down_move(), "base_up also reads as a down move")

    missing = [p.key for p in PATTERNS if p.key not in FIXTURES]
    ok(not missing, f"no fixture for: {missing}")

    for key, (base, shape) in FIXTURES.items():
        pat = BY_KEY[key]
        fired = keys(BASES[base]() + shape)
        ok(key in fired, f"{key}: did not fire (got {sorted(fired)})")
        if key not in fired:
            continue

        s = fired[key]
        if pat.dir != "zone":
            ok(s.plan["direction"] == pat.dir,
               f"{key}: direction {s.plan['direction']} != {pat.dir}")
        ok(s.confluence["checks"]["zone"], f"{key}: zone check false")
        p = s.plan
        if p["direction"] == "long":
            ok(p["entry"] > p["stop"], f"{key}: long entry {p['entry']} <= stop {p['stop']}")
            ok(p["target"] > p["entry"], f"{key}: long target {p['target']} <= entry")
        else:
            ok(p["entry"] < p["stop"], f"{key}: short entry {p['entry']} >= stop {p['stop']}")
            ok(p["target"] < p["entry"], f"{key}: short target {p['target']} >= entry")
        ok(p["rr"] > 0, f"{key}: rr {p['rr']}")

        dirs = {v.plan["direction"] for v in fired.values()}
        ok(len(dirs) == 1, f"{key}: fixture produced both directions {dirs}")
        if key in MIRROR:
            ok(MIRROR[key] not in fired,
               f"{key}: also fired its mirror {MIRROR[key]}")

    for label, base, shape, banned in NEAR_MISS:
        fired = keys(BASES[base]() + shape)
        ok(banned not in fired, f"near-miss [{label}]: {banned} fired")

    # p14: two-candle patterns are Daily or Hourly only
    eng = base_down() + FIXTURES["bull_engulfing"][1]
    on_daily = keys(eng).get("bull_engulfing")
    on_15m = scan(eng, "TEST", "15m", lookback=1)
    ok(on_daily is not None and on_daily.confluence["checks"]["timeframe_ok"],
       "engulfing not marked timeframe-ok on Daily")
    ok(all(not s.confluence["checks"]["timeframe_ok"] for s in on_15m
           if s.key == "bull_engulfing"),
       "engulfing passed the timeframe gate on 15m")
    ok(all(s.confluence["of"] == len(s.confluence["checks"]) for s in on_15m),
       "confluence score denominator mismatch")

    print(f"{len(PATTERNS)} patterns, {checks} checks, {len(fails)} failures")
    for f in fails:
        print("  FAIL", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
