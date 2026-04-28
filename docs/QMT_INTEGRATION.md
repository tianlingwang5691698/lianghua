# QMT Integration Guide

## Local Environment Check

Windows setup:

```bash
docs/QMT_WINDOWS_SETUP.md
```

```bash
make qmt-env
```

The check verifies:

```text
operating system
QMT_CLIENT_PATH
QMT_ACCOUNT_ID
xtquant Python package
live order execution remains disabled
```

QMT/miniQMT Python trading is usually Windows-based. The macOS 国联证券 App is not enough for Python QMT integration.

## Current Status

QMT is only a disabled adapter stub.

```text
QMT_ENABLED=false
LIVE_TRADING_ENABLED=false
```

The adapter must reject all orders until real QMT integration is implemented and reviewed.

## Required Before QMT Simulation

1. Confirm broker account has QMT or miniQMT access.
2. Confirm local QMT client path.
3. Implement account query, position query, order placement, and fill sync.
4. Keep `LIVE_TRADING_ENABLED=false` during simulation.

## Required Before Live Trading

1. Paper trading report exists.
2. QMT simulation runs without rejected sync errors.
3. Manual stop is tested.
4. Max order quantity is configured.
5. Full order/fill audit log is verified.
6. User explicitly approves live trading.

## Forbidden

```text
Do not enable QMT order execution while QmtBroker still returns "qmt adapter not implemented".
Do not bypass BasicRiskManager.
Do not expose live order buttons on dashboard before live approval.
```

## Acceptance Checklist

- `/qmt/status` shows configured state.
- Dashboard shows QMT state as read-only.
- QMT adapter rejects orders by default.
- No frontend live trading action exists.
