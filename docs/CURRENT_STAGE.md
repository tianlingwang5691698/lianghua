# Current Stage

## Stage

Paper trading validation and risk/audit hardening.

Live trading is not started.

Current milestone:

```text
paper-validation-mvp
```

## Completed

- Repo foundation, memory rules, and per-step commits.
- FastAPI backend and Next.js dashboard.
- Backtest engine, CSV data, and moving average strategy.
- Paper broker, paper trading engine, orders, fills, positions.
- Risk limits, manual stop state, dashboard control.
- Audit log table, writer, read-only API, and dashboard display.
- Paper run history, metrics, evaluation status, and report API.
- Local acceptance script and report export.
- Disabled QMT and Tushare stubs.

## Not Completed

- Real QMT connection.
- QMT account and position sync.
- QMT simulation order placement.
- Real market data provider.
- Production deployment.
- Live trading.

## Forbidden Now

- Do not enable live order execution.
- Do not expose live or QMT order buttons.
- Do not make real market data network calls by default.
- Do not bypass paper evaluation and audit evidence.
- Do not bypass `make check`; it includes live/QMT guardrails.

## Hard Gates

```text
TRADING_MODE=paper
LIVE_TRADING_ENABLED=false
QMT_ENABLED=false
```

Live trading work requires the exact approval phrase:

```text
批准开始实盘实现
```

## Next Step

Move into `paper-validation-plus` and continue improving paper validation before QMT/live work.
