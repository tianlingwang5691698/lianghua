# Quant Trading Tool

A-share quantitative trading system with backtest, paper trading, risk control, dashboard, and future QMT live adapter.

## Current Stage

MVP framework only. Default mode is paper trading. Live trading is disabled by design.

## Stack

- Backend: Python + FastAPI
- Frontend: Next.js
- Database: PostgreSQL
- Cache/Queue: Redis
- Trading adapter: Paper first, QMT later

## Quick Start

Recommended local startup:

```bash
cp .env.example .env
./scripts/dev.sh
```

If Docker is unavailable, use SQLite fallback:

```bash
DATABASE_URL=sqlite:///./local-dev.db ./scripts/migrate_db.sh
DATABASE_URL=sqlite:///./local-dev.db ./scripts/run_api.sh
```

Frontend:

```bash
cd apps/web && npm install && npm run dev
```

Verify:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/health/db
```

## Common Commands

```bash
make help
make dev
make check
make config
make migrate
make backtest
make paper-report
make acceptance
```

Equivalent scripts:

```bash
./scripts/run_api.sh
./scripts/test.sh
```

Initialize database:

```bash
./scripts/migrate_db.sh
```

Run sample backtest:

```bash
./scripts/run_sample_backtest.sh
```

## Paper Trading

See:

```bash
docs/PAPER_TRADING.md
```

## Acceptance

See:

```bash
docs/ACCEPTANCE.md
```

## QMT Integration

See:

```bash
docs/QMT_INTEGRATION.md
```

## Live Readiness

See:

```bash
docs/LIVE_READINESS.md
```

## Current Status

See:

```bash
docs/PROJECT_STATUS.md
docs/CURRENT_STAGE.md
docs/MILESTONES.md
```

## Market Data

See:

```bash
docs/MARKET_DATA.md
```

## CI

GitHub Actions runs:

```bash
./scripts/check_all.sh
```

This includes config checks, live/QMT guardrails, backend tests, frontend audit, and frontend build.

See:

```bash
docs/CI.md
```

Run all checks:

```bash
./scripts/check_all.sh
```

Run database migrations:

```bash
./scripts/migrate_db.sh
```

Development-only table creation:

```bash
./scripts/init_db.sh
```

Start local development stack:

```bash
./scripts/dev.sh
```

## Local Development

See:

```bash
docs/LOCAL_DEV.md
```
