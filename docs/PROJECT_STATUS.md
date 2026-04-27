# Project Status

## Completed

### Phase 1: Repo Foundation

- Monorepo structure.
- FastAPI backend.
- Next.js dashboard.
- PostgreSQL and Redis compose file.
- SQLAlchemy models.
- Database init command.
- Test workflow.

### Phase 2: Backtest

- Strategy interface.
- Minimal backtest engine.
- Fee, stamp tax, and slippage model.
- Result metrics.
- Moving average strategy.
- CSV historical bar loader.

### Phase 3: Paper Trading

- Paper broker with cash, positions, orders, fills, and rejections.
- Paper trading engine.
- Paper records persistence.
- Paper query API.
- Sample paper run API.
- Dashboard for account, positions, orders, fills, and risk state.
- Paper run history, metrics, and pass/fail evaluation.
- Audit log table, writer, read-only API, and dashboard display.
- Manual stop dashboard control and paper-run blocking.

### Phase 4: QMT Simulation Preparation

- Disabled QMT broker stub.
- Read-only QMT status API.
- Dashboard QMT status display.
- QMT integration guardrails.

### Phase 5: Live Readiness Preparation

- Live readiness checklist.
- Explicit live approval gate.
- Risk limits:

```text
max order quantity
single-symbol exposure
total exposure
daily loss limit
manual stop
live trading disabled by default
```

## Not Completed

- Real QMT connection.
- QMT account query.
- QMT position query.
- QMT simulation order placement.
- QMT order/fill sync.
- Live trading.
- Real market data provider.
- Production deployment.

## Current Hard Rules

```text
TRADING_MODE=paper
LIVE_TRADING_ENABLED=false
QMT_ENABLED=false
```

Do not implement live order execution until the user explicitly says:

```text
批准开始实盘实现
```

## Next Recommended Entry

Improve strategy validation before any live work.

Recommended next task:

```text
Add configurable paper evaluation thresholds.
```
