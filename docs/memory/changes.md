# Minimal Change Log

## 2026-04-27

- Initialized repository framework.
- Added project memory mechanism.
- Added rule: each step must state plan position before work and provide one next-step suggestion after completion.
- Added API health test and common run/test scripts.
- Added SQLAlchemy trading models for orders, fills, positions, and trade logs.
- Added explicit database initialization command for SQLAlchemy models.
- Added strategy interface and minimal backtest engine.
- Added backtest commission, stamp tax, and slippage model.
- Added backtest result metrics for market value, total assets, and return rate.
- Added moving average cross strategy that emits buy/sell signals only.
- Added CSV historical bar loader and sample backtest script.
- Added paper broker cash, position, order status, and rejection handling.
- Added paper trading engine connecting strategy signals, risk checks, and paper broker execution.
- Added API service to persist paper orders, fills, positions, and rejection logs.
- Added read-only paper trading API for account, positions, orders, and fills.
- Connected dashboard to read-only paper trading APIs for account, positions, orders, and fills.
- Added API endpoint to run sample paper trading and persist results.
- Added dashboard button to trigger sample paper trading via Next API proxy.
- Added risk config for max order quantity, live trading disable switch, and manual stop flag.
- Added dashboard display for risk status and manual stop flag.
- Added paper trading usage guide and Phase 3 acceptance checklist.
- Added disabled QMT broker adapter stub with broker interface placeholders.
- Added QMT configuration settings and read-only QMT status API.
- Added dashboard display for read-only QMT status.
- Added QMT integration guide and rejected premature QMT execution plan.
- Added live trading readiness checklist and explicit approval gate.
- Added risk checks for single-symbol exposure, total exposure, and daily loss limit.
- Added dashboard display for exposure and daily loss risk limits.
- Added project status overview with completed phases, gaps, and next entry point.
- Added market data provider interface and CSV provider implementation.
- Updated sample backtest and paper runner to use MarketDataProvider.
- Added market data status API and dashboard display.
- Added disabled Tushare market data provider stub and status flags.
- Added dashboard display for Tushare enabled and token-set status.
- Added market data guide and rejected default network data access.
- Added GitHub Actions workflow for Python tests.
