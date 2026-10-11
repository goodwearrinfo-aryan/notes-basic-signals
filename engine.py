#!/usr/bin/env python3
"""Signal engine for the 19 candlestick patterns in the Notes Basic notebook.

Every threshold cites the page it came from. Thresholds the notebook states
qualitatively ("big body", "almost the same") are marked DERIVED in THRESHOLDS
— those are numbers I chose so the rule could execute, and they are the first
thing to tune against real charts.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass, field, asdict
from typing import Callable, Optional

# --------------------------------------------------------------------------- #
# thresholds                                                                  #
# --------------------------------------------------------------------------- #

THRESHOLDS = {
    # p2 "small and thin body" — DERIVED
    "doji_body_max": 0.10,
    # p8/p9/p11 "long wick" vs body — DERIVED
    "long_wick_min": 2.0,
    # p7/p9 "the other wick should be small" — DERIVED
    "small_wick_max": 0.15,
    # p12 body bigger than a doji but still small — DERIVED
    "spin_body_max": 0.34,
    # p13 "wicks are almost nil" — DERIVED
    "marubozu_body_min": 0.92,
    # p13/p17/p18 "big candle" — body must be at least this share of range — DERIVED
    "big_body_min": 0.55,
    # p17 "stays inside the Red Candle's Cover" — DERIVED
    "harami_small_body_max": 0.50,
    # p18/p19 explicit: close 50% into the prior body
    "pierce_min": 0.50,
    # p20/p21 "upper high of both candles should be almost the same" — DERIVED
    "tweezer_tol_atr": 0.15,
    # p6 "when the market comes near that point" — DERIVED
    "near_zone_atr": 0.75,
    # p1 "the previous time" — how far back to look for swing levels — DERIVED
    "pivot_k": 2,
    "zone_cluster_atr": 0.60,
    # p23 above 50 EMA and 200 EMA = bullish
    "trend_ema_fast": 50,
    "trend_ema_slow": 200,
    # p16 volume compared to its own average — DERIVED window
    "vol_avg_len": 20,
    # p22/p23 RSI gates
    "rsi_overbought": 70.0,
    "rsi_oversold": 30.0,
    # p25 1:2 ratio
    "min_rr": 2.0,
    # p23/p26 daily timeframe default for zone quality
    "timeframes_zone_ok": ("Daily", "Hourly"),
}


# --------------------------------------------------------------------------- #
# bars and context                                                            #
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Bar:
    t: str
    o: float
    h: float
    l: float
    c: float
    v: float = 0.0


def body(b: Bar) -> float:
    return abs(b.c - b.o)


def rng(b: Bar) -> float:
    return max(b.h - b.l, 1e-9)


def up_wick(b: Bar) -> float:
    return b.h - max(b.o, b.c)


def dn_wick(b: Bar) -> float:
    return min(b.o, b.c) - b.l


def is_bull(b: Bar) -> bool:
    return b.c > b.o


def is_bear(b: Bar) -> bool:
    return b.c < b.o


def body_pct(b: Bar) -> float:
    return body(b) / rng(b)


@dataclass
class Ctx:
    bars: list
    i: int
    atr: float
    ema_fast: Optional[float]
    ema_slow: Optional[float]
    rsi: Optional[float]
    vol_avg: Optional[float]
    support: Optional[dict]
    resistance: Optional[dict]
    cmp: float = 0.0

    def at(self, back: int) -> Bar:
        return self.bars[self.i - back]

    def span(self, n: int) -> list:
        return self.bars[self.i - n + 1:self.i + 1]

    def near_support(self) -> bool:
        return self.support is not None

    def near_resistance(self) -> bool:
        return self.resistance is not None

    def down_move(self, n: int = 20) -> bool:
        if self.i < n:
            return False
        return self.bars[self.i].c < self.bars[self.i - n].c

    def up_move(self, n: int = 20) -> bool:
        if self.i < n:
            return False
        return self.bars[self.i].c > self.bars[self.i - n].c

    def vol_high(self) -> bool:
        if not self.vol_avg:
            return False
        return self.bars[self.i].v >= 1.25 * self.vol_avg


# --------------------------------------------------------------------------- #
# indicators                                                                  #
# --------------------------------------------------------------------------- #

def ema(vals: list, period: int) -> Optional[float]:
    if len(vals) < period:
        return None
    k = 2.0 / (period + 1.0)
    e = sum(vals[:period]) / period
    for x in vals[period:]:
        e = x * k + e * (1 - k)
    return e


def rsi(vals: list, period: int = 14) -> Optional[float]:
    if len(vals) < period + 1:
        return None
    gains = losses = 0.0
    for j in range(1, period + 1):
        d = vals[j] - vals[j - 1]
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
    ag, al = gains / period, losses / period
    for j in range(period + 1, len(vals)):
        d = vals[j] - vals[j - 1]
        ag = (ag * (period - 1) + max(d, 0.0)) / period
        al = (al * (period - 1) + max(-d, 0.0)) / period
    if al == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + ag / al)


def atr(bars: list, period: int = 14) -> float:
    if len(bars) < 2:
        return 1e-9
    trs = []
    for j in range(1, len(bars)):
        h, l, pc = bars[j].h, bars[j].l, bars[j - 1].c
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    use = trs[-period:]
    return max(sum(use) / len(use), 1e-9)


def swing_levels(bars: list, upto: int, k: int):
    highs, lows = [], []
    for j in range(k, upto - k):
        win = bars[j - k:j + k + 1]
        if bars[j].h >= max(b.h for b in win):
            highs.append(bars[j].h)
        if bars[j].l <= min(b.l for b in win):
            lows.append(bars[j].l)
    return highs, lows


def cluster(levels: list, tol: float) -> list:
    out = []
    for lv in sorted(levels):
        if out and lv - out[-1]["anchor"] <= tol:
            g = out[-1]
            g["vals"].append(lv)
            g["anchor"] = sum(g["vals"]) / len(g["vals"])
        else:
            out.append({"vals": [lv], "anchor": lv})
    return [{"level": g["anchor"], "touches": len(g["vals"])} for g in out]


def nearest(levels: list, price: float, a: float, max_dist: float,
            above: bool, lo: float, hi: float):
    """Nearest zone the current bar is engaged with.

    p6 says "when the market comes near that point" — a wide confirmation
    candle (Marubozu, engulfing, morning star) closes well away from the level
    it bounced off, so proximity also accepts a level inside the bar's range.
    """
    best = None
    for L in levels:
        lv = L["level"]
        d = (lv - price) / a if above else (price - lv) / a
        inside = (price <= lv <= hi + 0.25 * a) if above else (lo - 0.25 * a <= lv <= price)
        if (-0.35 <= d <= max_dist or inside) and (best is None or abs(d) < abs(best["dist"])):
            best = dict(L)
            best["dist"] = d
    return best


def build_ctx(bars: list, i: int) -> Ctx:
    hist = bars[:i + 1]
    closes = [b.c for b in hist]
    a = atr(hist)
    k = THRESHOLDS["pivot_k"]
    sh, sl = swing_levels(hist, len(hist), k)
    tol = a * THRESHOLDS["zone_cluster_atr"]
    supp = cluster(sl, tol)
    res = cluster(sh, tol)
    price = closes[-1]
    md = THRESHOLDS["near_zone_atr"]
    va = None
    n = THRESHOLDS["vol_avg_len"]
    vols = [b.v for b in hist]
    if len(vols) > n and sum(vols) > 0:
        va = sum(vols[-(n + 1):-1]) / n
    # a 2- or 3-bar pattern often touches the zone with its first bar and closes
    # away from it, so engage the zone with the recent extreme, not just the close
    reach = hist[-3:]
    return Ctx(
        bars=bars, i=i, atr=a,
        ema_fast=ema(closes, THRESHOLDS["trend_ema_fast"]),
        ema_slow=ema(closes, THRESHOLDS["trend_ema_slow"]),
        rsi=rsi(closes), vol_avg=va,
        support=nearest(supp, price, a, md, False,
                        min(b.l for b in reach), max(b.h for b in reach)),
        resistance=nearest(res, price, a, md, True,
                           min(b.l for b in reach), max(b.h for b in reach)),
        cmp=price,
    )


# --------------------------------------------------------------------------- #
# hits                                                                        #
# --------------------------------------------------------------------------- #

@dataclass
class Hit:
    note: str
    dir: Optional[str] = None
    entry: Optional[str] = None
    stop: Optional[str] = None
    target: Optional[str] = None
    extra: dict = field(default_factory=dict)


def _big(b: Bar) -> bool:
    return body_pct(b) >= THRESHOLDS["big_body_min"]


# ---- single-candle families ------------------------------------------------ #

def det_hammer(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["spin_body_max"]:
        return None
    if dn_wick(b) < THRESHOLDS["long_wick_min"] * max(body(b), c.atr * 0.05):
        return None
    if up_wick(b) > THRESHOLDS["small_wick_max"] * rng(b):
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p9 bullish reversal into support", dir="long")


def det_inverted_hammer(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["spin_body_max"]:
        return None
    if up_wick(b) < THRESHOLDS["long_wick_min"] * max(body(b), c.atr * 0.05):
        return None
    if dn_wick(b) > THRESHOLDS["small_wick_max"] * rng(b):
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p8 buyers stepping in under support", dir="long")


def det_hanging_man(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["spin_body_max"]:
        return None
    if dn_wick(b) < THRESHOLDS["long_wick_min"] * max(body(b), c.atr * 0.05):
        return None
    if up_wick(b) > THRESHOLDS["small_wick_max"] * rng(b):
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p10 buyers weak after a run up", dir="short",
               stop="pattern_high")


def det_shooting_star(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["spin_body_max"]:
        return None
    if up_wick(b) < THRESHOLDS["long_wick_min"] * max(body(b), c.atr * 0.05):
        return None
    if dn_wick(b) > THRESHOLDS["small_wick_max"] * rng(b):
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p11 sellers rejected the high", dir="short",
               stop="pattern_high")


def det_dragonfly(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["doji_body_max"] * 2:
        return None
    if dn_wick(b) < 0.65:
        return None
    if dn_wick(b) / rng(b) < 0.65:
        return None
    if up_wick(b) / rng(b) > THRESHOLDS["small_wick_max"]:
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p7 long lower tail on demand", dir="long")


def det_gravestone(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["doji_body_max"] * 2:
        return None
    if up_wick(b) / rng(b) < 0.65:
        return None
    if dn_wick(b) / rng(b) > THRESHOLDS["small_wick_max"]:
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p4 sellers dominated the high", dir="short")


def det_doji(c: Ctx):
    b = c.at(0)
    if body_pct(b) > THRESHOLDS["doji_body_max"]:
        return None
    if rng(b) / c.atr < 0.6:
        return None
    if c.near_resistance() and c.up_move():
        return Hit("p2 indecision at supply — only the low break is tradeable",
                   dir="short", entry="break_low", stop="pattern_high")
    if c.near_support() and c.down_move():
        return Hit("p3 indecision at demand — only the high break is tradeable",
                   dir="long", entry="break_high", stop="pattern_low")
    return None


def det_spinning_top(c: Ctx):
    b = c.at(0)
    bp = body_pct(b)
    if not (THRESHOLDS["doji_body_max"] < bp <= THRESHOLDS["spin_body_max"]):
        return None
    lo, up_ = dn_wick(b) / rng(b), up_wick(b) / rng(b)
    if min(lo, up_) < 0.25 or abs(lo - up_) > 0.25:
        return None
    if c.up_move() and c.near_resistance():
        return Hit("p12 top, buyers trapped", dir="short",
                   entry="break_low", stop="pattern_high")
    if c.down_move() and c.near_support():
        return Hit("p12 bottom, sellers trapped", dir="long",
                   entry="break_high", stop="pattern_low")
    return None


def det_marubozu(c: Ctx):
    b = c.at(0)
    if body_pct(b) < THRESHOLDS["marubozu_body_min"]:
        return None
    if rng(b) / c.atr < 1.0:
        return None
    if is_bull(b) and c.down_move() and c.near_support():
        return Hit("p13 full-bodied green, buyers in control", dir="long",
                   entry="close", stop="pattern_low")
    if is_bear(b) and c.up_move() and c.near_resistance():
        return Hit("p13 full-bodied red, sellers in control", dir="short",
                   entry="close", stop="pattern_high")
    return None


# ---- two-candle families --------------------------------------------------- #

def det_bull_engulf(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (is_bear(p) and is_bull(b)):
        return None
    if min(p.o, p.c) < min(b.o, b.c) or max(p.o, p.c) > max(b.o, b.c):
        return None
    if body(b) <= body(p):
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p14 green body swallows red body", dir="long",
               entry="break_prev_high")


def det_bear_engulf(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (is_bull(p) and is_bear(b)):
        return None
    if min(p.o, p.c) < min(b.o, b.c) or max(p.o, p.c) > max(b.o, b.c):
        return None
    if body(b) <= body(p):
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p14 red body swallows green body", dir="short",
               entry="break_prev_low")


def det_bull_harami(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (_big(p) and is_bear(p) and is_bull(b)):
        return None
    if body(b) / max(body(p), 1e-9) > THRESHOLDS["harami_small_body_max"]:
        return None
    if b.h > max(p.o, p.c) or b.l < min(p.o, p.c):
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p17 small green inside the red body", dir="long",
               entry="break_high")


def det_bear_harami(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (_big(p) and is_bull(p) and is_bear(b)):
        return None
    if body(b) / max(body(p), 1e-9) > THRESHOLDS["harami_small_body_max"]:
        return None
    if b.h > max(p.o, p.c) or b.l < min(p.o, p.c):
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p17 small red inside the green body", dir="short",
               entry="break_low")


def det_piercing(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (_big(p) and is_bear(p) and is_bull(b)):
        return None
    if b.o >= p.c:
        return None
    mid = (p.o + p.c) / 2.0
    if b.c < mid or b.c >= p.o:
        return None
    if (b.c - p.c) / max(body(p), 1e-9) < THRESHOLDS["pierce_min"]:
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p18 recovered more than half the red body", dir="long")


def det_dark_cloud(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (_big(p) and is_bull(p) and is_bear(b)):
        return None
    if b.o <= p.c:
        return None
    mid = (p.o + p.c) / 2.0
    if b.c > mid or b.c <= p.o:
        return None
    if (p.c - b.c) / max(body(p), 1e-9) < THRESHOLDS["pierce_min"]:
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p19 fell more than half the green body", dir="short")


def det_tweezer_top(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (is_bull(p) and is_bear(b)):
        return None
    if abs(p.h - b.h) > THRESHOLDS["tweezer_tol_atr"] * c.atr:
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p20 equal highs, buyers could not extend", dir="short",
               stop="pattern_high")


def det_tweezer_bottom(c: Ctx):
    p, b = c.at(1), c.at(0)
    if not (is_bear(p) and is_bull(b)):
        return None
    if abs(p.l - b.l) > THRESHOLDS["tweezer_tol_atr"] * c.atr:
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p21 equal lows, sellers could not extend", dir="long",
               stop="pattern_low")


# ---- three-candle families ------------------------------------------------- #

def det_morning_star(c: Ctx):
    a1, a2, a3 = c.at(2), c.at(1), c.at(0)
    if not (_big(a1) and is_bear(a1) and is_bull(a3) and _big(a3)):
        return None
    if body_pct(a2) > 0.30:
        return None
    if a3.c < (a1.o + a1.c) / 2.0:
        return None
    if not (c.down_move() and c.near_support()):
        return None
    return Hit("p36 red + doji + green off demand", dir="long")


def det_evening_star(c: Ctx):
    a1, a2, a3 = c.at(2), c.at(1), c.at(0)
    if not (_big(a1) and is_bull(a1) and is_bear(a3) and _big(a3)):
        return None
    if body_pct(a2) > 0.30:
        return None
    if a3.c > (a1.o + a1.c) / 2.0:
        return None
    if not (c.up_move() and c.near_resistance()):
        return None
    return Hit("p36 green + doji + red off supply", dir="short")


# --------------------------------------------------------------------------- #
# registry                                                                    #
# --------------------------------------------------------------------------- #

@dataclass
class Pattern:
    key: str
    name: str
    dir: str
    n_bars: int
    page: str
    detect: Callable
    precondition: str
    entry: str
    stop: str
    target: str
    confirm: bool
    timeframe: str
    shape: str = ""


PATTERNS: list[Pattern] = [
    Pattern("hammer", "Hammer", "long", 1, "p9", det_hammer,
            "down move into support/demand", "break_high", "pattern_low",
            "opposite_zone", True, "any",
            "small body at top, lower wick >= 2x body, upper wick small"),
    Pattern("inverted_hammer", "Inverted Hammer", "long", 1, "p8",
            det_inverted_hammer, "down move into support/demand",
            "break_high", "pattern_low", "opposite_zone", True, "any",
            "small body at bottom, upper wick >= 2x body, lower wick small"),
    Pattern("hanging_man", "Hanging Man", "short", 1, "p10", det_hanging_man,
            "up move into resistance/supply", "break_low", "pattern_high",
            "opposite_zone", True, "any",
            "hammer shape but printed after a rally"),
    Pattern("shooting_star", "Shooting Star", "short", 1, "p11",
            det_shooting_star, "up move into resistance/supply",
            "break_low", "pattern_high", "opposite_zone", True, "any",
            "tiny body at bottom, long upper wick, no lower wick"),
    Pattern("dragonfly_doji", "Dragonfly Doji (T)", "long", 1, "p7",
            det_dragonfly, "down move into support/demand", "close",
            "pattern_low", "opposite_zone", False, "any",
            "lower tail >= 65% of range, body at the top"),
    Pattern("gravestone_doji", "Gravestone Doji (inverted T)", "short", 1,
            "p4", det_gravestone, "up move into resistance/supply",
            "break_low", "pattern_high", "opposite_zone", False, "any",
            "upper tail >= 65% of range, body at the bottom"),
    Pattern("doji", "Doji", "zone", 1, "p2-p3", det_doji,
            "up move into supply, or down move into demand", "break_low",
            "pattern_high", "opposite_zone", True, "any",
            "body <= 10% of range, real range (not a quiet bar)"),
    Pattern("spinning_top", "Spinning Top / Bottom", "zone", 1, "p12",
            det_spinning_top, "after a sustained move in either direction",
            "break_high", "pattern_low", "opposite_zone", True, "any",
            "small body with two near-equal wicks"),
    Pattern("marubozu", "Marubozu", "zone", 1, "p13", det_marubozu,
            "down move + support for green, up move + resistance for red",
            "close", "pattern_low", "opposite_zone", False, "any",
            "body >= 92% of range and at least 1 ATR wide"),
    Pattern("bull_engulfing", "Bullish Engulfing", "long", 2, "p14",
            det_bull_engulf, "down move into support/demand",
            "break_prev_high", "pattern_low", "opposite_zone", False,
            "Daily or Hourly", "green body covers the previous red body"),
    Pattern("bear_engulfing", "Bearish Engulfing", "short", 2, "p14",
            det_bear_engulf, "up move into resistance/supply",
            "break_prev_low", "pattern_high", "opposite_zone", False,
            "Daily or Hourly", "red body covers the previous green body"),
    Pattern("bull_harami", "Bullish Harami", "long", 2, "p17",
            det_bull_harami, "down move into support/demand", "break_high",
            "pattern_low", "opposite_zone", False, "any",
            "small green body fully inside the previous big red body"),
    Pattern("bear_harami", "Bearish Harami", "short", 2, "p17",
            det_bear_harami, "up move into resistance/supply", "break_low",
            "pattern_high", "opposite_zone", False, "any",
            "small red body fully inside the previous big green body"),
    Pattern("piercing", "Piercing Pattern", "long", 2, "p18", det_piercing,
            "down move into support/demand", "close", "pattern_low",
            "opposite_zone", False, "any",
            "gap-down open, closes over 50% into the red body"),
    Pattern("dark_cloud", "Dark Cloud Cover", "short", 2, "p19",
            det_dark_cloud, "up move into resistance/supply", "close",
            "pattern_high", "opposite_zone", False, "any",
            "gap-up open, closes over 50% down into the green body"),
    Pattern("tweezer_top", "Tweezer Top", "short", 2, "p20", det_tweezer_top,
            "up move into resistance/supply, not sideways", "close",
            "pattern_high", "opposite_zone", False, "any",
            "equal highs within 0.15 ATR, green then red"),
    Pattern("tweezer_bottom", "Tweezer Bottom", "long", 2, "p21",
            det_tweezer_bottom, "down move into support/demand, not sideways",
            "close", "pattern_low", "opposite_zone", False, "any",
            "equal lows within 0.15 ATR, red then green"),
    Pattern("morning_star", "Morning Star", "long", 3, "p36",
            det_morning_star, "down move into support/demand", "close",
            "pattern_low", "opposite_zone", False, "any",
            "big red, small-bodied middle, big green closing past the midpoint"),
    Pattern("evening_star", "Evening Star", "short", 3, "p36",
            det_evening_star, "up move into resistance/supply", "close",
            "pattern_high", "opposite_zone", False, "any",
            "big green, small-bodied middle, big red closing past the midpoint"),
]

BY_KEY = {p.key: p for p in PATTERNS}


# --------------------------------------------------------------------------- #
# trade plan                                                                  #
# --------------------------------------------------------------------------- #

def _levels(bars: list, i: int, n: int):
    win = bars[i - n + 1:i + 1]
    return max(b.h for b in win), min(b.l for b in win)


def plan(pat: Pattern, hit: Hit, ctx: Ctx) -> dict:
    n = pat.n_bars
    hi, lo = _levels(ctx.bars, ctx.i, n)
    close = ctx.bars[ctx.i].c
    direction = hit.dir or pat.dir
    entry_ref = hit.entry or pat.entry
    stop_ref = hit.stop or pat.stop

    if direction == "long":
        entry = {
            "close": close,
            "break_high": hi + 0.05 * ctx.atr,
            "break_prev_high": ctx.bars[ctx.i - n + 1].h + 0.05 * ctx.atr,
            "break_low": lo - 0.05 * ctx.atr,
            "break_prev_low": ctx.bars[ctx.i - n + 1].l - 0.05 * ctx.atr,
        }[entry_ref]
        stop = {"pattern_high": hi, "pattern_low": lo,
                "zone": (ctx.support or {"level": lo})["level"]}[stop_ref]
        if stop >= entry:
            stop = lo
        risk = entry - stop
        opp = (ctx.resistance or {}).get("level")
        target = opp if opp and opp > entry else entry + THRESHOLDS["min_rr"] * risk
    else:
        entry = {
            "close": close,
            "break_low": lo - 0.05 * ctx.atr,
            "break_prev_low": ctx.bars[ctx.i - n + 1].l - 0.05 * ctx.atr,
            "break_high": hi + 0.05 * ctx.atr,
            "break_prev_high": ctx.bars[ctx.i - n + 1].h + 0.05 * ctx.atr,
        }[entry_ref]
        stop = {"pattern_high": hi, "pattern_low": lo,
                "zone": (ctx.resistance or {"level": hi})["level"]}[stop_ref]
        if stop <= entry:
            stop = hi
        risk = stop - entry
        opp = (ctx.support or {}).get("level")
        target = opp if opp and opp < entry else entry - THRESHOLDS["min_rr"] * risk

    rr = (abs(target - entry) / risk) if risk > 0 else 0.0
    return {
        "direction": direction, "entry_ref": entry_ref, "stop_ref": stop_ref,
        "entry": round(entry, 2), "stop": round(stop, 2),
        "target": round(target, 2), "risk": round(risk, 2),
        "reward": round(abs(target - entry), 2), "rr": round(rr, 2),
        "meets_min_rr": rr >= THRESHOLDS["min_rr"],
        "pattern_high": round(hi, 2), "pattern_low": round(lo, 2),
    }


TF_ALIAS = {"1d": "Daily", "daily": "Daily", "1h": "Hourly", "60m": "Hourly",
            "hourly": "Hourly", "15m": "15 min", "5m": "5 min"}


def confluence(pat: Pattern, hit: Hit, ctx: Ctx, timeframe: str = "Daily") -> dict:
    d = hit.dir or pat.dir
    checks = {}
    if d == "long":
        checks["trend_ema"] = bool(ctx.ema_fast and ctx.ema_slow
                                   and ctx.cmp > ctx.ema_fast > ctx.ema_slow)
        checks["rsi_not_overbought"] = ctx.rsi is None or ctx.rsi < THRESHOLDS["rsi_overbought"]
        checks["zone"] = ctx.support is not None
    else:
        checks["trend_ema"] = bool(ctx.ema_fast and ctx.ema_slow
                                   and ctx.cmp < ctx.ema_fast < ctx.ema_slow)
        checks["rsi_not_oversold"] = ctx.rsi is None or ctx.rsi > THRESHOLDS["rsi_oversold"]
        checks["zone"] = ctx.resistance is not None
    checks["volume_confirms"] = ctx.vol_high()
    # p14: two-candle patterns are only taken on Daily or Hourly
    tf = TF_ALIAS.get(str(timeframe).lower(), str(timeframe))
    checks["timeframe_ok"] = pat.timeframe == "any" or tf in pat.timeframe
    score = sum(1 for v in checks.values() if v)
    return {"checks": checks, "score": score, "of": len(checks)}


def size_position(capital: float, risk_pct: float, entry: float,
                  stop: float) -> int:
    risk = abs(entry - stop)
    return int(capital * risk_pct / risk) if risk > 0 else 0


# --------------------------------------------------------------------------- #
# scan                                                                        #
# --------------------------------------------------------------------------- #

@dataclass
class Signal:
    symbol: str
    timeframe: str
    bar_time: str
    key: str
    name: str
    page: str
    note: str
    plan: dict
    confluence: dict
    indicators: dict
    bars: list = field(default_factory=list)


def scan(bars: list, symbol: str = "?", timeframe: str = "Daily",
         lookback: int = 1, only: Optional[list] = None) -> list:
    out = []
    start = max(60, len(bars) - lookback)
    for i in range(min(start, len(bars)), len(bars)):
        ctx = build_ctx(bars, i)
        for pat in PATTERNS:
            if only and pat.key not in only:
                continue
            if len(bars) < i + 1 or i - pat.n_bars + 1 < 0:
                continue
            hit = pat.detect(ctx)
            if not hit:
                continue
            out.append(Signal(
                symbol=symbol, timeframe=timeframe,
                bar_time=bars[i].t, key=pat.key, name=pat.name,
                page=pat.page, note=hit.note,
                plan=plan(pat, hit, ctx),
                confluence=confluence(pat, hit, ctx, timeframe),
                indicators={
                    "atr": round(ctx.atr, 2),
                    "rsi": round(ctx.rsi, 1) if ctx.rsi else None,
                    "ema50": round(ctx.ema_fast, 2) if ctx.ema_fast else None,
                    "ema200": round(ctx.ema_slow, 2) if ctx.ema_slow else None,
                    "vol_avg": round(ctx.vol_avg) if ctx.vol_avg else None,
                    "vol": bars[i].v,
                    "support": round(ctx.support["level"], 2) if ctx.support else None,
                    "resistance": round(ctx.resistance["level"], 2) if ctx.resistance else None,
                },
                bars=[{"o": b.o, "h": b.h, "l": b.l, "c": b.c, "t": b.t}
                      for b in ctx.bars[i - pat.n_bars + 1:i + 1]],
            ))
    return out


def bars_from_rows(rows) -> list:
    bars = []
    for r in rows:
        bars.append(Bar(str(r.get("t") or r.get("Date") or ""),
                        float(r["o"] if "o" in r else r["Open"]),
                        float(r["h"] if "h" in r else r["High"]),
                        float(r["l"] if "l" in r else r["Low"]),
                        float(r["c"] if "c" in r else r["Close"]),
                        float(r.get("v", r.get("Volume", 0)) or 0)))
    return bars


def load_csv(path: str) -> list:
    with open(path, newline="") as f:
        return bars_from_rows(list(csv.DictReader(f)))


# --------------------------------------------------------------------------- #
# rulebook generation                                                         #
# --------------------------------------------------------------------------- #

def patterns_json() -> list:
    """Registry metadata for the generated rulebook and the combined studio."""
    return [{"n": n, "key": p.key, "name": p.name, "dir": p.dir,
             "bars": p.n_bars, "page": p.page, "precondition": p.precondition,
             "entry": p.entry, "stop": p.stop, "target": p.target,
             "confirm": p.confirm, "timeframe": p.timeframe, "shape": p.shape}
            for n, p in enumerate(PATTERNS, 1)]


def rulebook_md() -> str:
    L = ["# Signal Rulebook",
         "",
         "Generated from `engine.py` — the code and this document cannot drift apart.",
         "Re-generate with `python3 signals/engine.py --rulebook signals/rulebook.md`.",
         "",
         "Entry, stop and target are resolved by the engine at signal time. "
         "`break_high` means the order is armed one tick past the pattern extreme; "
         "a signal that is not yet broken is reported with its trigger price, not as a fill.",
         "",
         "| # | Pattern | Dir | Bars | Notebook | Timeframes |",
         "|---|---------|-----|------|----------|------------|"]
    for n, p in enumerate(PATTERNS, 1):
        L.append(f"| {n} | {p.name} | {p.dir} | {p.n_bars} | {p.page} | {p.timeframe} |")
    L.append("")
    L.append("---")
    for n, p in enumerate(PATTERNS, 1):
        if p.dir == "zone":
            plan_line = ("**Entry:** long `break_high` / close, short `break_low` / close"
                         "  ·  **Stop:** long `pattern_low`, short `pattern_high`"
                         "  ·  **Target:** opposite_zone")
        else:
            plan_line = (f"**Entry:** {p.entry}  ·  **Stop:** {p.stop}"
                         "  ·  **Target:** {p.target}")
        L += ["", f"## {n}. {p.name}  `{p.key}`",
              f"- **Direction:** {p.dir}  ·  **Bars:** {p.n_bars}  ·  **Source:** {p.page}  ·  **Timeframes:** {p.timeframe}",
              f"- **Shape:** {p.shape}",
              f"- **Precondition:** {p.precondition}",
              f"- {plan_line}",
              f"- **Needs confirmation bar:** {'yes' if p.confirm else 'no'}"]
    L += ["", "---", "", "## Filters applied to every signal (p15)",
          "",
          "The notebook's 7-step process, as scored by `confluence()`:",
          "",
          "- `trend_ema` — p23: long only above 50 EMA and 200 EMA, short only below both.",
          "- `zone` — p1/p6: a clustered swing level within "
          f"{THRESHOLDS['near_zone_atr']} ATR of the close.",
          "- `volume_confirms` — p16: signal-bar volume at least 1.25x its 20-bar average.",
          "- `rsi_not_overbought` / `rsi_not_oversold` — p22.",
          "- Risk gate — p25: the plan must offer at least 1:2, otherwise "
          "`meets_min_rr` is false and the signal is reported but not tradeable.",
          "",
          "## Sizing (p25)",
          "",
          "`quantity = capital * risk_pct / |entry - stop|`, floored to whole shares.",
          ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- #
# cli                                                                         #
# --------------------------------------------------------------------------- #

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rulebook", metavar="PATH", help="write the generated rulebook")
    ap.add_argument("--list", action="store_true", help="list patterns")
    ap.add_argument("--csv", metavar="PATH", help="bars file: t,o,h,l,c,v")
    ap.add_argument("--symbol", default="?")
    ap.add_argument("--timeframe", default="Daily")
    ap.add_argument("--lookback", type=int, default=1)
    ap.add_argument("--only", default="", help="comma-separated pattern keys")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.list:
        for n, p in enumerate(PATTERNS, 1):
            print(f"{n:2d}  {p.key:20s} {p.dir:6s} {p.page:8s} {p.name}")
        print(f"\n{len(PATTERNS)} patterns")
        return 0

    if a.rulebook:
        with open(a.rulebook, "w") as f:
            f.write(rulebook_md())
        print(f"wrote {a.rulebook} ({len(PATTERNS)} patterns)")
        return 0

    if not a.csv:
        ap.error("need --csv (see --list / --rulebook)")
    bars = load_csv(a.csv)
    sigs = scan(bars, a.symbol, a.timeframe, a.lookback,
                [s for s in a.only.split(",") if s] or None)
    if a.json:
        print(json.dumps([asdict(s) for s in sigs], indent=2))
        return 0
    if not sigs:
        print("no signals")
    for s in sigs:
        p = s.plan
        print(f"{s.bar_time}  {s.name:26s} {p['direction']:5s} "
              f"entry {p['entry']}  stop {p['stop']}  tgt {p['target']}  "
              f"rr {p['rr']}  conf {s.confluence['score']}/{s.confluence['of']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
