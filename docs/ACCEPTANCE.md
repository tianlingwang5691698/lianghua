# Local Acceptance

## Scope

This validates the paper-trading workflow only. It does not approve or enable live trading.

## Prerequisites

```bash
cp .env.example .env
./scripts/run_api.sh
```

Run API in one terminal, then run acceptance in another terminal:

```bash
make acceptance
```

## Workflow

```text
config check
database migration
API health check
sample paper run
paper report export
```

## Pass Criteria

- `LIVE_TRADING_ENABLED=false`
- `QMT_ENABLED=false`
- database migrations complete
- `/health` returns ok
- sample paper run is either completed or blocked by manual stop
- `reports/paper-report.json` is exported
- report includes `summary`, `runs`, and `audit_logs`

## Promotion Rule

A strategy is not ready for promotion unless recent paper runs meet:

```text
evaluation_status=pass
```

Live trading remains blocked until explicit approval:

```text
批准开始实盘实现
```
