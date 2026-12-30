#!/usr/bin/env python3
"""Checks for backtest.py: fills, the paired control, the edge bar, no lookahead.

Run:  python3 test_backtest.py      (or pytest test_backtest.py)
"""
from __future__ import annotations

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import backtest as bt  # noqa: E402
from engine import Bar  # noqa: E402


def B(o, h, l, c, v=1_000_000):
    return Bar("x", o, h, l, c, v)


def test_breakout_entry_gapping_past_the_trigger_fills_at_the_open():
    bars = [B(100, 101, 99, 100), B(103, 104, 102, 103)]
    plan = {"direction": "long", "entry_ref": "break_high", "entry": 101.0}
    assert bt.entry_fill(plan, bars, 0) == (1, 103)


def test_untriggered_breakout_never_fills():
    bars = [B(100, 101, 99, 100)] + [B(100, 100.5, 99, 100)] * 5
    plan = {"direction": "long", "entry_ref": "break_high", "entry": 102.0}
    assert bt.entry_fill(plan, bars, 0) is None


def test_stop_gapped_through_fills_at_the_open():
    bars = [B(100, 100, 100, 100), B(95, 96, 94, 95)]
    assert bt.manage("long", 100, 98, 104, bars, 0) == (1, 95, "stop")


def test_target_gap_is_not_credited_beyond_the_target():
    bars = [B(100, 100, 100, 100), B(110, 111, 109, 110)]
    assert bt.manage("long", 100, 98, 104, bars, 0) == (1, 104, "target")


def test_bar_touching_both_counts_the_stop():
    bars = [B(100, 100, 100, 100), B(100, 105, 97, 100)]
    assert bt.manage("long", 100, 98, 104, bars, 0)[2] == "stop"


def test_intrabar_fill_bar_that_reaches_the_stop_is_stopped():
    bars = [B(100, 102, 97, 101)]
    assert bt.manage("long", 101, 98, 106, bars, 0, fill_bar_stop=True) == (0, 98, "stop")


def test_time_exit_at_the_close_after_max_hold():
    bars = [B(100, 100, 100, 100)] + [B(100, 101, 99, 100.5)] * 5
    assert bt.manage("long", 100, 90, 120, bars, 0, max_hold=3) == (3, 100.5, "time")


def test_costs_are_charged_both_sides():
    assert bt.pnl_usd("long", 100, 100, cost_bps=10) == -2.0
    assert abs(bt.pnl_usd("short", 100, 90, cost_bps=0) - 100.0) < 1e-9


def test_under_thirty_trades_is_insufficient_data():
    strat = [{"pnl": 10.0}] * 29
    assert bt.verdict(strat, [{"pnl": -1.0}] * 29, trials=19)["verdict"] == "insufficient_data"


def test_edge_needs_all_four_and_trials_deflate():
    rng = random.Random(1)
    strat = [{"pnl": rng.gauss(12, 10)} for _ in range(200)]
    ctrl = [{"pnl": rng.gauss(0, 10)} for _ in range(200)]
    assert bt.verdict(strat, ctrl, trials=19)["verdict"] == "edge"
    assert bt.verdict(strat, [{"pnl": 50.0}] * 200, trials=19)["verdict"] == "no_edge"
    weak = [{"pnl": rng.gauss(1.0, 10)} for _ in range(200)]
    assert bt.verdict(weak, ctrl, trials=1_000_000)["verdict"] == "no_edge"


def _walk(n, seed):
    rng = random.Random(seed)
    bars, px = [], 100.0
    for _ in range(n):
        o = px
        c = o * (1 + rng.gauss(0, 0.02))
        h = max(o, c) * (1 + abs(rng.gauss(0, 0.006)))
        l = min(o, c) * (1 - abs(rng.gauss(0, 0.006)))
        bars.append(Bar("x", o, h, l, c, rng.uniform(5e5, 2e6)))
        px = c
    return bars


def test_no_lookahead_future_bars_do_not_change_past_trades():
    bars = _walk(330, seed=3)
    full = bt.run(bars, "S", warmup=200)
    cut = bt.run(bars[:300], "S", warmup=200)
    for key in full:
        a = [t for t in full[key]["strat"]]
        b = cut[key]["strat"]
        # every trade closed inside the shorter history is identical in the longer one
        assert a[:len(b)] == b, key


def test_every_strategy_trade_has_a_paired_control():
    bars = _walk(330, seed=4)
    out = bt.run(bars, "S", warmup=200)
    for key, books in out.items():
        assert len(books["control"]) == len(books["strat"]), key


def test_control_is_reproducible():
    bars = _walk(300, seed=5)
    assert bt.run(bars, "S", warmup=200) == bt.run(bars, "S", warmup=200)


if __name__ == "__main__":
    fails = 0
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        try:
            t()
        except AssertionError as e:
            fails += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"{len(tests)} backtest checks, {fails} failures")
    sys.exit(1 if fails else 0)
