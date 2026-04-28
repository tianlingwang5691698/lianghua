# QMT Windows Setup

## Purpose

Prepare a Windows machine for future QMT simulation.

This does not enable order execution.

## Required

```text
Windows machine
Broker account with QMT or miniQMT access
Installed QMT or miniQMT client
Python environment with xtquant
Project .env configured but QMT_ENABLED=false first
```

## Safe .env Example

```text
TRADING_MODE=paper
LIVE_TRADING_ENABLED=false
QMT_ENABLED=false
QMT_ACCOUNT_ID=your_qmt_account_id
QMT_CLIENT_PATH=C:\path\to\qmt
MARKET_DATA_PROVIDER=csv
```

## Future Simulation .env

Only after adapter implementation and review:

```text
TRADING_MODE=paper
LIVE_TRADING_ENABLED=false
QMT_ENABLED=true
MARKET_DATA_PROVIDER=qmt
```

## Check

```bash
make qmt-env
```

Expected before implementation:

```text
LIVE_ORDER_EXECUTION=disabled_by_project_rule
```

## Do Not

```text
Do not set LIVE_TRADING_ENABLED=true.
Do not expose account password or token in .env.
Do not enable QMT order execution before the adapter is implemented.
Do not bypass risk checks.
```
