# Accepted Decisions

## D001: Paper trading first

Status: accepted
Date: 2026-04-27

Decision:
Default trading mode is paper. Live trading must remain disabled until risk control, audit log, kill switch, and paper trading validation are implemented.

## D002: Strategy cannot call broker directly

Status: accepted
Date: 2026-04-27

Decision:
Strategy outputs signals only. Risk module checks signals/orders. Broker adapter executes approved orders only.

## D003: QMT is the preferred future A-share live adapter

Status: accepted
Date: 2026-04-27

Decision:
Reserve broker adapter interface for QMT/miniQMT. Do not bind core system to QMT before paper trading is stable.

## D004: Every step must declare plan position and next suggestion

Status: accepted
Date: 2026-04-27

Decision:
Before starting each implementation step, state which phase and task from `docs/PROJECT_PLAN.md` it belongs to. After completing the step, provide one recommended next step.
