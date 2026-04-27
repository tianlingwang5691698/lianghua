# Paper Trading Guide

## Run

1. Start infra:

```bash
docker compose up -d
```

2. Init database:

```bash
./scripts/migrate_db.sh
```

3. Start API:

```bash
./scripts/run_api.sh
```

4. Start dashboard:

```bash
cd apps/web
npm run dev
```

## Use

Open dashboard and click:

```text
运行样例模拟盘
```

This only runs local sample data through paper trading.

## Report API

```bash
curl http://127.0.0.1:8000/paper/report
```

Export locally:

```bash
make paper-report
```

Local acceptance:

```bash
make acceptance
```

Requires the API to be running. See `docs/ACCEPTANCE.md`.

The report returns:

```text
summary
runs
audit_logs
```

## Safety Defaults

```text
TRADING_MODE=paper
LIVE_TRADING_ENABLED=false
MANUAL_STOP=false
MAX_ORDER_QUANTITY=10000
```

Live trading remains blocked unless explicitly enabled in config and future live adapter code.

## Acceptance Checklist

- Strategy emits signals only.
- Risk manager checks orders before broker execution.
- Paper broker manages cash, positions, fills, and rejected orders.
- Paper orders, fills, positions, and rejection logs persist to database.
- Dashboard shows account, positions, orders, fills, and risk status.
- Sample paper run can be triggered from the dashboard.
- Paper run history persists return rate, filled order count, rejected order count, and evaluation status.
- Manual stop blocks sample paper trading and records an audit event.

## Evaluation Rule

Each paper run is marked:

```text
pass: return_rate >= PAPER_MIN_RETURN_RATE and rejected_order_count <= PAPER_MAX_REJECTED_ORDERS
fail: return_rate < PAPER_MIN_RETURN_RATE or rejected_order_count > PAPER_MAX_REJECTED_ORDERS
```

Default thresholds:

```text
PAPER_MIN_RETURN_RATE=0.0
PAPER_MAX_REJECTED_ORDERS=0
```

Current sample strategy may fail if it ends with lower cash after buying. A fail result is valid evidence; it means the strategy is not ready for promotion.

## Development Note

`./scripts/init_db.sh` is development-only. Prefer migrations:

```bash
./scripts/migrate_db.sh
```
