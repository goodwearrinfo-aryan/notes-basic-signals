# Signal Rulebook

Generated from `engine.py` — the code and this document cannot drift apart.
Re-generate with `python3 signals/engine.py --rulebook signals/rulebook.md`.

Entry, stop and target are resolved by the engine at signal time. `break_high` means the order is armed one tick past the pattern extreme; a signal that is not yet broken is reported with its trigger price, not as a fill.

| # | Pattern | Dir | Bars | Notebook | Timeframes |
|---|---------|-----|------|----------|------------|
| 1 | Hammer | long | 1 | p9 | any |
| 2 | Inverted Hammer | long | 1 | p8 | any |
| 3 | Hanging Man | short | 1 | p10 | any |
| 4 | Shooting Star | short | 1 | p11 | any |
| 5 | Dragonfly Doji (T) | long | 1 | p7 | any |
| 6 | Gravestone Doji (inverted T) | short | 1 | p4 | any |
| 7 | Doji | zone | 1 | p2-p3 | any |
| 8 | Spinning Top / Bottom | zone | 1 | p12 | any |
| 9 | Marubozu | zone | 1 | p13 | any |
| 10 | Bullish Engulfing | long | 2 | p14 | Daily or Hourly |
| 11 | Bearish Engulfing | short | 2 | p14 | Daily or Hourly |
| 12 | Bullish Harami | long | 2 | p17 | any |
| 13 | Bearish Harami | short | 2 | p17 | any |
| 14 | Piercing Pattern | long | 2 | p18 | any |
| 15 | Dark Cloud Cover | short | 2 | p19 | any |
| 16 | Tweezer Top | short | 2 | p20 | any |
| 17 | Tweezer Bottom | long | 2 | p21 | any |
| 18 | Morning Star | long | 3 | p36 | any |
| 19 | Evening Star | short | 3 | p36 | any |

---

## 1. Hammer  `hammer`
- **Direction:** long  ·  **Bars:** 1  ·  **Source:** p9  ·  **Timeframes:** any
- **Shape:** small body at top, lower wick >= 2x body, upper wick small
- **Precondition:** down move into support/demand
- **Entry:** break_high  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** yes

## 2. Inverted Hammer  `inverted_hammer`
- **Direction:** long  ·  **Bars:** 1  ·  **Source:** p8  ·  **Timeframes:** any
- **Shape:** small body at bottom, upper wick >= 2x body, lower wick small
- **Precondition:** down move into support/demand
- **Entry:** break_high  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** yes

## 3. Hanging Man  `hanging_man`
- **Direction:** short  ·  **Bars:** 1  ·  **Source:** p10  ·  **Timeframes:** any
- **Shape:** hammer shape but printed after a rally
- **Precondition:** up move into resistance/supply
- **Entry:** break_low  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** yes

## 4. Shooting Star  `shooting_star`
- **Direction:** short  ·  **Bars:** 1  ·  **Source:** p11  ·  **Timeframes:** any
- **Shape:** tiny body at bottom, long upper wick, no lower wick
- **Precondition:** up move into resistance/supply
- **Entry:** break_low  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** yes

## 5. Dragonfly Doji (T)  `dragonfly_doji`
- **Direction:** long  ·  **Bars:** 1  ·  **Source:** p7  ·  **Timeframes:** any
- **Shape:** lower tail >= 65% of range, body at the top
- **Precondition:** down move into support/demand
- **Entry:** close  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 6. Gravestone Doji (inverted T)  `gravestone_doji`
- **Direction:** short  ·  **Bars:** 1  ·  **Source:** p4  ·  **Timeframes:** any
- **Shape:** upper tail >= 65% of range, body at the bottom
- **Precondition:** up move into resistance/supply
- **Entry:** break_low  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 7. Doji  `doji`
- **Direction:** zone  ·  **Bars:** 1  ·  **Source:** p2-p3  ·  **Timeframes:** any
- **Shape:** body <= 10% of range, real range (not a quiet bar)
- **Precondition:** up move into supply, or down move into demand
- **Entry:** long `break_high` / close, short `break_low` / close  ·  **Stop:** long `pattern_low`, short `pattern_high`  ·  **Target:** opposite_zone
- **Needs confirmation bar:** yes

## 8. Spinning Top / Bottom  `spinning_top`
- **Direction:** zone  ·  **Bars:** 1  ·  **Source:** p12  ·  **Timeframes:** any
- **Shape:** small body with two near-equal wicks
- **Precondition:** after a sustained move in either direction
- **Entry:** long `break_high` / close, short `break_low` / close  ·  **Stop:** long `pattern_low`, short `pattern_high`  ·  **Target:** opposite_zone
- **Needs confirmation bar:** yes

## 9. Marubozu  `marubozu`
- **Direction:** zone  ·  **Bars:** 1  ·  **Source:** p13  ·  **Timeframes:** any
- **Shape:** body >= 92% of range and at least 1 ATR wide
- **Precondition:** down move + support for green, up move + resistance for red
- **Entry:** long `break_high` / close, short `break_low` / close  ·  **Stop:** long `pattern_low`, short `pattern_high`  ·  **Target:** opposite_zone
- **Needs confirmation bar:** no

## 10. Bullish Engulfing  `bull_engulfing`
- **Direction:** long  ·  **Bars:** 2  ·  **Source:** p14  ·  **Timeframes:** Daily or Hourly
- **Shape:** green body covers the previous red body
- **Precondition:** down move into support/demand
- **Entry:** break_prev_high  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 11. Bearish Engulfing  `bear_engulfing`
- **Direction:** short  ·  **Bars:** 2  ·  **Source:** p14  ·  **Timeframes:** Daily or Hourly
- **Shape:** red body covers the previous green body
- **Precondition:** up move into resistance/supply
- **Entry:** break_prev_low  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 12. Bullish Harami  `bull_harami`
- **Direction:** long  ·  **Bars:** 2  ·  **Source:** p17  ·  **Timeframes:** any
- **Shape:** small green body fully inside the previous big red body
- **Precondition:** down move into support/demand
- **Entry:** break_high  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 13. Bearish Harami  `bear_harami`
- **Direction:** short  ·  **Bars:** 2  ·  **Source:** p17  ·  **Timeframes:** any
- **Shape:** small red body fully inside the previous big green body
- **Precondition:** up move into resistance/supply
- **Entry:** break_low  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 14. Piercing Pattern  `piercing`
- **Direction:** long  ·  **Bars:** 2  ·  **Source:** p18  ·  **Timeframes:** any
- **Shape:** gap-down open, closes over 50% into the red body
- **Precondition:** down move into support/demand
- **Entry:** close  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 15. Dark Cloud Cover  `dark_cloud`
- **Direction:** short  ·  **Bars:** 2  ·  **Source:** p19  ·  **Timeframes:** any
- **Shape:** gap-up open, closes over 50% down into the green body
- **Precondition:** up move into resistance/supply
- **Entry:** close  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 16. Tweezer Top  `tweezer_top`
- **Direction:** short  ·  **Bars:** 2  ·  **Source:** p20  ·  **Timeframes:** any
- **Shape:** equal highs within 0.15 ATR, green then red
- **Precondition:** up move into resistance/supply, not sideways
- **Entry:** close  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 17. Tweezer Bottom  `tweezer_bottom`
- **Direction:** long  ·  **Bars:** 2  ·  **Source:** p21  ·  **Timeframes:** any
- **Shape:** equal lows within 0.15 ATR, red then green
- **Precondition:** down move into support/demand, not sideways
- **Entry:** close  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 18. Morning Star  `morning_star`
- **Direction:** long  ·  **Bars:** 3  ·  **Source:** p36  ·  **Timeframes:** any
- **Shape:** big red, small-bodied middle, big green closing past the midpoint
- **Precondition:** down move into support/demand
- **Entry:** close  ·  **Stop:** pattern_low  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

## 19. Evening Star  `evening_star`
- **Direction:** short  ·  **Bars:** 3  ·  **Source:** p36  ·  **Timeframes:** any
- **Shape:** big green, small-bodied middle, big red closing past the midpoint
- **Precondition:** up move into resistance/supply
- **Entry:** close  ·  **Stop:** pattern_high  ·  **Target:** {p.target}
- **Needs confirmation bar:** no

---

## Filters applied to every signal (p15)

The notebook's 7-step process, as scored by `confluence()`:

- `trend_ema` — p23: long only above 50 EMA and 200 EMA, short only below both.
- `zone` — p1/p6: a clustered swing level within 0.75 ATR of the close.
- `volume_confirms` — p16: signal-bar volume at least 1.25x its 20-bar average.
- `rsi_not_overbought` / `rsi_not_oversold` — p22.
- Risk gate — p25: the plan must offer at least 1:2, otherwise `meets_min_rr` is false and the signal is reported but not tradeable.

## Sizing (p25)

`quantity = capital * risk_pct / |entry - stop|`, floored to whole shares.
