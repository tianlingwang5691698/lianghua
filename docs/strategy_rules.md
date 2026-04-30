# Strategy Rules

## MA Reversion W MACD Buy Setup

Status: draft-for-implementation
Date: 2026-04-30

Strategy id: `ma_reversion_w_macd`

Purpose:
Mark buy setups where price is stretched below short moving averages, tests the MA77/MA99 area, and MACD selling momentum clearly contracts toward the zero axis while price forms a W-like two-test structure.

Default moving averages:

```text
MA7, MA13, MA77, MA99
```

Buy setup:

```text
1. Price is below MA7 and MA13 with negative deviation.
2. Price is close to MA77 or MA99.
3. Recent price action has two lows.
4. The second low may break below the first low.
5. MACD histogram at the second low must be higher than at the first low.
6. MACD histogram must contract toward the zero axis.
7. Buy is confirmed when price closes back above MA7 or breaks the W neckline.
```

Important rule:

```text
Price may make a lower low, but MACD selling momentum must not make a lower low.
```

Initial parameters:

```text
short deviation threshold: -2%
MA77/MA99 support distance: 3%
W lookback: 34 bars
MACD contraction: 3 bars toward zero
confirmation window after second low: 8 bars
order quantity: 100
```
