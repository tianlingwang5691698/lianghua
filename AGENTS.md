# Project Rules

默认 concise mode。

## Product Direction

Build an A-share quant trading tool in this order:

1. Backtest
2. Paper trading
3. QMT simulation
4. Small live trading

Live trading is not allowed until risk control, logs, manual kill switch, and paper trading validation exist.

## Architecture Rules

- Strategy must not call broker directly.
- Strategy only outputs signals.
- Risk module converts or rejects signals before orders.
- Broker adapter executes approved orders only.
- Paper broker is the default broker.
- Live broker must be enabled explicitly by config.
- All orders, fills, positions, and errors must be logged.

## Module Boundaries

```text
packages/core       shared entities and engine contracts
packages/data       market data adapters
packages/strategies strategy implementations
packages/risk       risk checks
packages/backtest   historical simulation
packages/broker     paper/qmt broker adapters
apps/api            FastAPI backend
apps/web            dashboard
```

## Implementation Rules

- Prefer small vertical slices.
- Add tests for core trading logic.
- Never hardcode account secrets.
- Never bypass risk checks.
- Keep broker adapters behind one interface.
- Use paper trading as default in every environment.

## Trading Safety Rules

Minimum before live trading:

- max total position ratio
- max single-symbol position ratio
- daily loss limit
- order amount limit
- blacklist
- manual kill switch
- full audit log
- paper trading report

## Coding Style

- Python: typed where practical
- API: FastAPI routers by domain
- Frontend: dashboard pages by feature
- Config: environment variables only

## Project Memory Rules

Before every non-trivial change:

1. Read `docs/memory/decisions.md`.
2. Read `docs/memory/rejected.md`.
3. Do not reintroduce rejected plans unless user explicitly approves.

After every implementation step:

1. Update `docs/memory/changes.md` with the smallest useful record.
2. Add a new decision only when behavior or architecture becomes durable.
3. Commit the step separately.

## Step Planning Rules

For every implementation step:

1. State the current phase and task from `docs/PROJECT_PLAN.md` before editing.
2. Complete the smallest useful change.
3. After commit, provide one recommended next step.
