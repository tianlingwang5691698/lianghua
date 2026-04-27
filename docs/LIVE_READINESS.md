# Live Trading Readiness Checklist

Live trading is not implemented.

This checklist defines the minimum gate before any live trading work can begin.

## Hard Blockers

```text
LIVE_TRADING_ENABLED must remain false.
QMT order execution must remain disabled.
Dashboard must not expose live order buttons.
```

## Required Evidence

1. Paper trading report with order/fill/position records.
2. Paper run history with return rate, filled order count, rejected order count, and evaluation status.
3. QMT simulation report with account, positions, orders, and fills synced.
4. Manual stop test evidence.
5. Risk config review:

```text
MAX_ORDER_QUANTITY
MANUAL_STOP
LIVE_TRADING_ENABLED
single-symbol exposure limit
daily loss limit
```

6. Audit log review:

```text
orders
fills
positions
trade_logs
paper_run_results
rejections
errors
```

## Required Controls

- Manual stop switch.
- Max order quantity.
- Max single-symbol exposure.
- Max total exposure.
- Daily loss limit.
- Rejection logging.
- Error logging.
- Operator confirmation before live mode.

## Approval Rule

Do not implement live order execution until the user explicitly says:

```text
批准开始实盘实现
```

Any weaker wording does not count.
