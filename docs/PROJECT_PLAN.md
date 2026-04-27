# Feasibility And Build Plan

## Recommended Path

Use local quant engine + paper broker + dashboard first. Reserve QMT adapter for future live trading.

## MVP Scope

1. Market data ingestion
2. Strategy signal generation
3. Risk check
4. Paper order execution
5. Position and trade records
6. Web dashboard

## Phase 1: Repo Foundation

- monorepo structure
- FastAPI health endpoint
- Next.js dashboard shell
- PostgreSQL and Redis docker compose
- shared trading entities

## Phase 2: Backtest

- historical bar loader
- strategy interface
- portfolio simulator
- fee/slippage model
- result report

## Phase 3: Paper Trading

- paper broker
- order lifecycle
- position accounting
- trade journal
- dashboard pages

## Phase 4: QMT Simulation

- QMT adapter interface
- account/position query
- order placement
- order/fill sync

## Phase 5: Live Trading

- explicit live config
- manual confirmation switch
- kill switch
- small capital rollout
