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
- Added GitHub Actions web build job.
- Added npm override for PostCSS to clear frontend audit findings.
- Added all-check script for backend tests, frontend audit, and frontend build.
- Updated CI to reuse the unified all-check script.
- Added Alembic migration setup and initial trading tables migration.
- Marked init_db as development-only and documented migrations as default database setup.
- Added Alembic upgrade test against a temporary SQLite database.
- Added Alembic migration execution test against SQLite and fixed migration URL override behavior.
- Added database health check endpoint.
- Added dashboard display for API and database health.
- Added local development startup script for Docker services, migrations, API, and web app.
- Added local development guide with SQLite fallback when Docker is unavailable.
- Added gitignore rules for local SQLite databases and log files.
- Updated README quick start to prefer the local development startup script and health checks.
- Added Makefile shortcuts for common development commands.
- Added startup configuration self-check for database URL and live trading safety flags.
- Added startup configuration self-check to the unified all-check workflow.
- Added read-only configuration status API and dashboard display.
- Added audit log model and migration for system event recording.
- Added audit log writer service and recorded paper trading events.
- Added read-only audit log API and dashboard display.
- Added runtime manual stop state API with audit logging.
- Added dashboard manual stop control through a Next.js API proxy.
- Blocked sample paper trading when manual stop is enabled and recorded an audit event.
- Added paper run result model and migration for paper validation summaries.
- Added read-only paper run history API and dashboard display.
- Added paper run metrics for return rate, filled orders, and rejected orders.
- Added paper run evaluation status based on return rate and rejected orders.
- Documented paper trading evaluation rules and updated project status.
- Added configurable paper evaluation thresholds for return rate and rejected orders.
- Exposed paper evaluation thresholds in config status and dashboard.
- Added read-only paper report API with run summary and audit events.
- Added paper report summary to the dashboard.
- Added local script and Makefile target to export paper report JSON.
- Added local paper acceptance script for config check, migrations, sample run, and report export.
- Added local acceptance document with workflow and pass criteria.
- Added current stage summary with completed work, gaps, and forbidden actions.
- Added guardrail check script for live trading and QMT disabled defaults.
- Added CI documentation for full checks and live/QMT guardrails.
- Added paper-validation-mvp milestone document.
- Added paper-validation-plus planned milestone.
- Added buy-and-hold strategy for paper validation comparison.
- Added QMT environment check script for client path, account id, and xtquant availability.
- Added standalone paper trading web page at /trading.
- Added disabled AkShare historical market data provider for optional A-share data.
- Restyled the standalone trading page into a paper trading terminal layout.
- Added ticker tape, five-level bid/ask, order ticket tabs, and risk meter to the paper trading terminal.
- Pointed web action proxy defaults at the dedicated local API port 18082.
- Added historical bars API and paper terminal K-line display backed by local CSV data.
- Added symbol switching on the paper terminal to reload local K-line data by query parameter.
- Added local CSV symbol discovery and watchlist links on the paper trading terminal.
- Added real-market readiness status and AkShare watchlist mode for the paper trading terminal.
- Installed AkShare dependency and defaulted AkShare historical bars to a recent one-year date range.
- Reworked the trading page into a professional multi-panel operator desk layout.
- Replaced the hand-drawn K-line area with Lightweight Charts candlesticks, volume, moving averages, and period tabs.
- Defaulted the real-market API script to the local SQLite paper database.
- Added local market data cache for `/data/bars` fallback when AkShare is unavailable.
- Added standard strategy signal API and connected chart markers to backend signals.
- Fixed trading page symbol normalization and chart volume scale rendering.
- Connected standard strategy signals to risk-checked Paper Broker execution.
- Added signal execution status endpoint and dashboard badges for pending, executed, and risk rejected signals.
- Added paper execution timeline API and dashboard log stream for signals, risk, orders, and fills.
- Replaced fixed dashboard cash display with computed paper account cash, market value, and total assets.
- Marked paper positions with latest market close and exposed unrealized PnL on the dashboard.
- Added latest price, market value, unrealized PnL, and PnL rate to paper positions and dashboard holdings.
- Filtered zero-quantity records from current paper positions.
- Added closed paper positions endpoint and dashboard closed-position history.
- Expanded dashboard order blotter with price, source, status, and rejection reason fields.
- Expanded dashboard fill blotter with order id, amount, and fill timestamp.
- Restyled the trading dashboard into a denser operator-terminal layout with compact typography and controls.
- Added A-share names, live-style K-line periods, and configurable moving average windows to the trading dashboard.

- Added a market data provider recommendation endpoint and dashboard panel for AkShare, Tushare, QMT, and JoinQuant.

- Added provider readiness flags and showed Tushare token/config status on the trading dashboard without enabling network data.

- Locked market data provider route: QMT real-time primary, Tushare research, AkShare fallback, JoinQuant research reference.

- Added disabled QMT market data provider stub for the future real-time source without QMT client calls.

- Added read-only QMT market data status to the API and trading dashboard.

- Reworked QMT environment preflight into a tested Python checker used by the shell script.

- Surfaced QMT environment preflight results in the QMT status API and trading dashboard.

- Added read-only QMT integration checklist API and dashboard panel for simulation prerequisites.

- Added Windows QMT setup documentation and safe .env guidance for future simulation.

- Changed market monitor from a flat watchlist to index and theme-sector groups for AI, robotics, defense, Tesla EV chain, and China EV leaders.

- Kept focus watchlist and added in-page K-line controls with MA, BOLL, MACD, and volume toggles.

- Expanded K-line history to 5000 bars, added OHLCV crosshair tape, and changed market/focus symbol selection to same-page buttons.

- Tuned the trading page toward a real terminal layout with sticky market/trade rails and a larger central chart.

- Consolidated bottom trading records into a terminal-style tab panel for positions, orders, fills, logs, bars, and strategy runs.

- Split the right execution rail into order book, order ticket, risk, and QMT status tabs.

- Changed the left market monitor into filterable, collapsible groups for indices, sectors, and watchlist symbols.

- Added cached/local quote fields to market monitor symbols and displayed latest price, change percent, and volume in the left tree.

- Added a manual market cache warmer for dashboard quotes and K-line cache, with network providers blocked unless explicitly allowed.

- Added dashboard cache status and a manual active-symbol cache refresh action through guarded API endpoints.

- Expanded the central quote header with operator-style fields for open, previous close, high, low, volume, amount, bar count, and strategy return.

- Relabeled the right-side order book as estimated depth and added a warning that real Level-2 market depth is not connected.

- Made the chart crosshair read OHLC from the candlestick series and pinned a visible cursor OHLCV tape over the chart.

- Added a K-line data coverage strip showing active period, first bar date, latest bar date, and data source.

- Added a K-line data gap indicator for daily and higher periods, while skipping minute-period gap checks to avoid lunch and overnight false positives.

- Added expandable K-line data gap details with from/to dates and gap day counts.

- Expanded the bottom K-line tab into a full OHLCV detail table with change, change percent, amplitude, volume, and amount columns.

- Added a browser-side CSV export button for the bottom K-line detail table.

- Added a data source capability endpoint and dashboard page that separates connected, planned, and missing AkShare/Tushare/QMT functions.

- Added a QMT preflight page that displays environment checks, checklist readiness, and QMT status without enabling QMT order execution.

- Added a QMT Windows setup guide page with safe .env values, future simulation values, and guardrails linked from QMT preflight.

- Added a QMT simulation roadmap page covering account query, position sync, order sync, simulated order flow, and fill sync without enabling QMT execution.

- Added the read-only QMT account query contract at /qmt/account with disabled/not-connected snapshots and tests; no real QMT connection or order execution enabled.

- Added the read-only QMT positions sync contract at /qmt/positions with disabled empty snapshots and tests; no real QMT connection or order execution enabled.

- Added the read-only QMT entrust sync contract at /qmt/orders with disabled empty snapshots and tests; no real QMT connection or execution enabled.

- Expanded long-period K-line requests to full available history, added AkShare index history support, and changed market monitor to HuShen/sector/watchlist tabs; current AkShare network may still fall back to old cache when proxy fails.

- Added full-history cache refresh visibility by exposing cache row count, first/latest dates, latest close, and returning warm-cache start/end metadata with a 20000-row default limit.

- Added operator-grade trading page keyboard interactions for K-line periods, market monitor views, and execution rail tabs with URL-synced state and a compact hotkey bar.

- Upgraded the execution rail ticket UI to an operator-style paper ticket with buy/sell/cancel zones, price ladders, quantity shortcuts, and risk limit context while keeping manual order execution disabled.

- Upgraded the quote tab into a paper quote and tape panel with simulated order imbalance, bid/ask volume bars, inside/outside volume, and estimated tick prints while clearly marking it as non-Level-2 data.

- Upgraded the bottom blotter with a shared filter, sticky table headers, numeric alignment, row hover states, and clearer side/status badges across positions, orders, fills, bars, and strategy runs.

- Added a read-only K-line data quality endpoint and chart warning banner for missing cache, short history, minute-window limits, AkShare readiness issues, and possible cache fallback.

- Added structured full-history cache refresh result handling with backend 502 failure details and a frontend success/failure result panel showing rows, date range, path, provider, and error type.

- Replaced the trading page provider list with a consolidated market data source status matrix showing AkShare, Tushare, and QMT purpose, enabled/configured/connected state, and source-specific readiness details.

- Added a final operator-density CSS pass that compresses the trading shell, account strip, hotkeys, market rail, K-line controls, chart area, execution rail, and bottom blotter for a denser desk layout.

- Clarified trading page market-data wording by adding a non-realtime/non-Level-2 status pill and changing AkShare/Tushare provider status from connection language to readiness language while keeping QMT as the only connection-oriented source.

- Synced the bottom terminal tab with the trading page URL via the bottom query parameter and kept K-line MA input state aligned with the ma query parameter.

- Upgraded market monitor sectors with structured theme codes, descriptions, leader flags, expanded AI/robotics/defense/Tesla-EV/domestic-EV watchlists, and changed the trading page default API base to 127.0.0.1:18082 for stable local server-side fetches.

- Added URL-synced market monitor sorting by gain, loss, and volume plus a core-only filter for sector/watchlist groups.

- Added per-market-group strength summaries showing up/down/flat counts, average change, and total volume in the market monitor.

- Added sector focus controls that switch the trading page to a group leader symbol and persist the focused sector in the URL for left-rail highlighting.

- Added a main-chart sector context panel that links the focused sector to the active K-line with sector name, leader symbols, breadth counts, average change, and total volume.

- Added a main-chart sector switch bar that lets users switch between focused sector symbols while preserving period, MA, indicators, sector, sort, and core filter URL state.

- Added core/all mode links inside the main-chart sector switch bar so users can toggle sector constituents without using the left monitor filter.

- Synced the main-chart sector switch bar order with the market_sort query so it follows volume, gain, and loss sorting from the market monitor.

- Added quote data status badges to the market monitor and sector switch bar so operators can distinguish CACHE, CSV, and NO DATA rows before trusting a quote.

- Expanded the K-line crosshair readout with OHLC, price change, percent change, volume, estimated turnover, MA, BOLL, and MACD values for the hovered bar.

- Added optional real turnover amount to Bar data, AkShare parsing, cache serialization, API bar payloads, K-line readouts, quote board, and K-line exports with estimated turnover fallback when amount is missing.

- Added a compact full-history cache refresh action directly in the main K-line panel while reusing the existing cache warmer result handling.

- Made successful cache refresh actions call Next router refresh so the trading page reloads K-line data and quote fields immediately after cache writes.

- Added cache refresh source hints that distinguish local CSV refreshes from external provider refreshes and warn about network/rate-limit risk.

- Added a two-step confirmation flow for non-CSV cache refreshes so external market data requests require an explicit second click, while local CSV refresh remains one-click.

- Added audit logging for market cache warm success and failure, recording provider, symbol, row count or error details.

- Classified market cache refresh audit events as market timeline events and displayed them with a 行情 label in the bottom log tab.

- Added bottom-log type filters for all, market, risk, order, fill, and audit events with combined text filtering.

- Synced the bottom log type filter to the log_type query parameter so timeline filters persist across refreshes and shared URLs.

- Synced the bottom text filter to the blotter_q query parameter so filtered blotter/log views persist across refreshes and shared URLs.

- Added CSV export for the bottom timeline using the currently filtered log rows, including event type labels and timestamps.

- Added fixed local trading panel service commands with API on 18082, web on 13001, hot reload, status/stop controls, and local service documentation.

- 2026-04-29: Hardened fixed trading panel service startup by clearing stale Next cache and launching API/Web through explicit exec commands; verified /trading and CSS return 200 on localhost:13001.

- 2026-04-29: Fixed chart controls by accepting Chinese commas in MA windows and rendering MACD on its own indicator pane with DIF/DEA lines; default indicators now include MACD.

- 2026-04-29: Added local watchlist add/remove controls and changed market monitor rows to ranked sector lists with symbol, name, latest price, change, volume, source, and leader/user badges.

- 2026-04-29: Added per-group market cache refresh controls with explicit external-provider confirmation so sector and watchlist rankings can be populated without default network calls.

- 2026-04-29: Added visible per-symbol progress for group cache refresh, including current symbol, done/total, failures, and progress bar before page reload.

- 2026-04-29: Changed group cache refresh to target only missing NO DATA symbols, disabling the action when a group is already fully cached.

- 2026-04-29: Added a separate force-refresh-all action for market groups with external-provider confirmation, while keeping missing-only refresh as the default safe path.

- 2026-04-29: Added quote latest_date to market monitor data and surfaced per-group cache freshness with latest date, stale count, and unknown count.

- 2026-04-29: Highlighted market groups by cache freshness status with FRESH, STALE, and UNKNOWN badges plus warning borders for stale or unknown rankings.

- 2026-04-29: Added per-symbol quote date to ranked market rows so each sector/watchlist entry shows the data date used for ranking.

- 2026-04-29: Added a fresh-only market filter that keeps only symbols matching each group latest quote date and shows hidden stale/unknown counts.

- 2026-04-29: Persisted market monitor layout preferences in localStorage and restored view, sort, core-only, and fresh-only settings when URL layout parameters are absent.

- 2026-04-29: Added a market monitor layout reset action that clears saved layout preferences and returns the URL to default view/sort/filter state.

- 2026-04-29: Persisted K-line control preferences in localStorage and added reset for period, MA windows, and indicator toggles when URL K-line params are absent.

- 2026-04-29: Reworked the chart cursor readout into a fixed trading-style quote bar with grouped OHLC, change, volume/amount, and indicator readouts.

- 2026-04-29: Added K-line visible-range quick controls for all data, recent one year, and recent three months using the chart time scale.

- 2026-04-29: Added a trading-style K-line data window that follows the crosshair and shows previous close, OHLC, change, amplitude, volume/amount, MA, BOLL, and MACD values.

- 2026-04-29: Fixed chart visibility by moving the quote readout out of the plot overlay, splitting volume and MACD into proportional chart panes, and adding a full-screen K-line maximize toggle.

- 2026-04-29: Added collapsible top quote and bottom data-window controls in the K-line chart so maximized mode can allocate more space to the main chart and indicator panes.

- 2026-04-29: Simplified the trading dashboard by removing non-essential K-line explanations, hotkey strip, cache/provider side panels, and default chart chrome so the market chart stays centered and visually dominant.

- 2026-04-29: Fixed flat cached K-line rendering by applying a visual-only minimum candle body for zero-range OHLC bars while preserving raw values for readouts and indicators.

- 2026-04-29: Added K-line pane ratio presets with a balanced default so the main chart, volume, and MACD panes use trader-style 50/25/25 proportions instead of tiny indicator panes.

- 2026-04-29: Replaced generic pane ratio buttons with trader-style chart modes: pure K, K plus volume, K plus indicator, and K plus volume plus indicator, each controlling visible lower panes on the same page.

- 2026-04-29: Added backend bar fallbacks so empty 1m/5m periods are derived from larger minute caches and empty week/month/year periods can aggregate day cache, preventing blank K-line charts when switching periods.

- 2026-04-29: Removed lower-minute K-line derivation so 1m/5m require original source/cache data; empty original minute periods now show an explicit no-original-market-data message.

- 2026-04-29: Tuned chart pane sizing so selected K-line combinations maximize together, with K-line dominant and volume/MACD data filling their own panes instead of staying compressed at the bottom.

- 2026-04-29: Filtered short AkShare demo-like daily caches from real-market chart and quote fallbacks, and simplified the market monitor group UI to compact status/actions/rank rows.

- 2026-04-29: Added an explicit Eastmoney market-data provider for direct A-share daily/minute K-line retrieval, provider diagnostics, and cache warm support while keeping it disabled unless configured.

- 2026-04-29: Added a disabled-by-default Hybrid market data provider that prioritizes Eastmoney live quotes, falls back across enabled historical/minute sources, and keeps local cache fallback through the API.

- 2026-04-29: Made hybrid dashboard reads cache-first and disabled live quote calls by default so page open/click interactions do not block on Eastmoney/AkShare timeouts.

- 2026-04-29: Added an explicit live quote endpoint and dashboard button so Eastmoney live quote requests run only on user action and fall back to cached quotes when they fail.

- 2026-04-30: Changed cache warm semantics so zero returned bars are treated as failed refreshes in API audit logs and dashboard refresh UI.

- 2026-04-30: Added trader-style double-click pane switching in the K-line chart so double-clicking volume shows K+volume and double-clicking MACD shows K+indicator, with a second double-click restoring K+volume+indicator.

- 2026-04-30: Changed K-line mouse-wheel behavior so the page scrolls by default and chart wheel zoom activates only after clicking the chart, then deactivates when clicking outside.
- 2026-04-30: Moved K-line period, MA, and indicator controls into the chart toolbar to reduce dashboard header clutter.
- 2026-04-30: Added a cursor-following price marker and label inside the K-line chart so crosshair movement shows the exact pointed price.
- 2026-04-30: Added MA value display beside the crosshair price marker so hovered K-line points show current moving-average prices.
- 2026-04-30: Changed K-line chart click behavior so clicking the chart toggles wheel zoom on/off, restoring page scroll on the second click.
- 2026-04-30: Added ma_reversion_w_macd buy setup rules, strategy signal generation, dashboard default MA7/MA13/MA77/MA99, and current-period buy markers.

## 2026-04-30
- Phase 3 / dashboard pages: added fetch timeout guard for trading page API reads, renamed bottom `策略` tab to `运行`, and exposed current/multi-period buy signal counts on the trading dashboard.
- Phase 3 / dashboard pages: increased trading page API timeout to 8s so full-history K-line reads do not fall back to empty while signal reads still succeed.
- Phase 3 / dashboard pages: aligned signal scan limits with chart history, added K-line date range display, and enabled period-specific 30m/60m ma_reversion_w_macd sensitivity on original minute bars.

## 2026-05-01
- Phase 3 / dashboard pages: added Tencent quote provider and config-gated batch live quote fallback for market monitor missing cache rows; K-line history remains cache-first and non-synthetic.
- Phase 3 / dashboard pages: added mirrored M-top sell signals to ma_reversion_w_macd and updated the trading dashboard to show buy/sell signal counts.
- Phase 3 / market data cache: added Tencent daily and original minute K-line fallback to hybrid market data, reset sector symbol clicks to day K, and verified board symbols can load day/1m/5m/15m/30m/60m bars without daily-to-minute derivation.
- Phase 3 / market data cache: removed the local 2000-row cap from Tencent K-line requests so minute periods request up to the dashboard/API 20000-row limit and show the provider-available original window.
- Phase 3 / market data cache: added incremental minute K-line cache warming for API and local scripts, plus a daily minute-cache runner for all dashboard symbols and minute periods.
- Phase 3 / strategy signal generation: added paired sell exits after ma_reversion_w_macd buy signals when rebound momentum recovers and fades, improving minute-level buy/sell balance.

## 2026-05-02
- Phase 2 / result report: added paired signal performance metrics for ma_reversion_w_macd and displayed closed trades, win rate, average return, profit factor, drawdown, and open trades on the trading panel.
- Phase 2 / result report: added a multi-period strategy performance table to the execution rail with buy/sell counts, closed trades, win rate, average return, and profit factor for each K-line period.
- Phase 2 / strategy interface: added `main_wave_trend` as a separate main-wave strategy and connected dashboard strategy switching, signal markers, performance metrics, and paper execution to the selected strategy.
- Phase 2 / result report: added a `main_wave_trend` parameter optimization endpoint and dashboard table ranking breakout lookback and volume multiplier combinations.
- Phase 2 / result report: added a minimum closed-trade filter for `main_wave_trend` optimization recommendations so tiny samples are not shown as preferred parameters.
- Phase 2 / result report: extended `main_wave_trend` optimization to compare exit modes and stop-loss percentages while keeping default strategy behavior unchanged.
- Phase 2 / strategy interface: added paper-only application of recommended `main_wave_trend` parameters through dashboard query params, signal metrics, and Paper Broker execution requests.
- Phase 2 / dashboard: displayed the currently applied `main_wave_trend` parameters in the K-line panel so chart signals and performance metrics are traceable to the active Paper-only parameter set.
- Phase 2 / result report: added clickable `main_wave_trend` optimization rows that open paired trade details with entry/exit times, prices, returns, holding signal count, and trigger reasons.
- Phase 2 / result report: added an equity curve and maximum drawdown marker to the `main_wave_trend` parameter trade detail view.
- Phase 2 / result report: grouped `main_wave_trend` optimization rows into green candidates when they have enough trades, positive average return, and max drawdown at or below 20%; weaker eligible rows are shown as watch-only.
- Phase 2 / result report: added a research-only cross-symbol `main_wave_trend` scan endpoint and dashboard candidate list for finding symbols with eligible positive-return, controlled-drawdown parameter sets.
- Phase 2 / result report: added sector labels and sort-reason metadata to cross-symbol `main_wave_trend` scan candidates so dashboard hits show their source theme and ranking basis.
- Phase 2 / strategy signal generation: added a research-only stock scoring API and dashboard panel that combines technical performance with sector context and reserved news/announcement/fundamental score slots.
- Phase 2 / strategy signal generation: added local research-event cache loading for news and announcements, exposed `/research/events`, and displayed recent research events in the dashboard score panel.
- Phase 3 / dashboard pages: made main-wave the primary dashboard strategy by default and overlaid rebound signals on the same K-line chart with separate labels and legend colors.
- Phase 3 / dashboard pages: defaulted the research news/announcement module to enabled, added research status/refresh endpoints, and added a dashboard refresh action that reads the cache without blocking on external fetchers.
- Phase 2 / research data input: added the Cninfo announcement fetcher for manual research refresh, including timeout, cache merge, and failure fallback to local research events.
- Phase 3 / dashboard pages: improved the research refresh result display to show Cninfo success/degraded state, fetched count, added count, cache count, and fetch error details.
- Phase 2 / research data input: added Eastmoney stock-news fetching as a supplemental source through AkShare, merged its normalized news events into the local research cache, and displayed per-source refresh results.
- Phase 2 / strategy signal generation: restricted buy/sell signal generation, optimization, scan, and dashboard markers to 15m, 30m, 60m, and day periods only.
- Phase 3 / dashboard data persistence: added the `research_events` database table and switched research score/events/refresh APIs to seed from JSON once, then read and write SQLite for deduplication and history.
- Phase 3 / dashboard pages: added a research-only event score trace API that explains each SQLite news/announcement event's sentiment, impact share, component delta, and final score delta.
- Phase 3 / dashboard pages: connected the research event score trace API to the right-side research panel, showing news/announcement component scores and top event score deltas.
- Phase 3 / dashboard pages: added clickable research event score details in the right-side research panel, showing summary, source, date, sentiment, impact, and score-delta explanation.
- Phase 3 / dashboard pages: made main-wave cross-symbol scanning explicit instead of blocking the default trading dashboard load, reducing first-page open time.
- Phase 2 / strategy signal generation: tightened the default `main_wave_trend` daily exit so主卖 no longer fires on minor MA/MACD weakness; it now uses protective loss, confirmed long-support failure after a real wave, or 5% trailing drawdown after a 12% peak gain.
- Phase 3 / dashboard pages: fixed the TradingChart React key warning by giving embedded K-line controls and MA legend/readout rows stable keys.
- Phase 2 / strategy signal generation: tightened the default `main_wave_trend` entry to require confirmed breakout quality: at least 1% above prior high, rising short/long MAs, volume expansion, and MACD strength near the recent histogram peak.
- Phase 2 / strategy signal generation: added `main_wave_trend` buy quality scoring and labels, exposed them through signal APIs, and displayed quality labels in chart markers and the strategy signal list.
- Phase 2 / strategy signal generation: added `short_swing_1_2d` as a separate daily 1-2 day short-swing strategy with volume-breakout entries, 1-2 day exits, API integration, and dashboard strategy selection.
- Phase 2 / research scoring: added an independent `main_wave_trend` research stock scan endpoint that ranks sector symbols by main-wave technical performance plus cached news/announcement research score, and wired the dashboard scan panel to that research-only endpoint.
- Phase 2 / research scoring: added an independent `short_swing_1_2d` daily stock scan endpoint that ranks current-day short-swing buy candidates by signal quality plus cached news/announcement research score, and added a separate dashboard panel for short-swing selection.
- Phase 3 / dashboard pages: added a `/daily-plan` page that aggregates Paper account/positions, main-wave research candidates, short-swing daily candidates, and cached news/announcement events into a daily review and tomorrow action checklist.
- Phase 3 / dashboard pages: bounded `/daily-plan` backend fetches with request timeouts so heavy research scans degrade to empty sections instead of blocking the daily plan page open.
- Phase 3 / dashboard pages: added persistent `daily_plan_items` records with confirm/reject status, API upsert/list endpoints, audit logging, and `/daily-plan` confirm/reject buttons for tomorrow action items.
- Phase 3 / dashboard pages: added daily plan review fields for execution status, outcome status, outcome return, and outcome notes; exposed summary hit-rate metrics and added `/daily-plan` buttons for executed/not executed/hit/miss review.
- Phase 3 / dashboard pages: added `/daily-plan/auto-review` to calculate next-day close return for saved plan items, mark hit/miss/skipped outcomes, audit automatic reviews, and expose an `/daily-plan` auto-review button.
- Phase 3 / dashboard pages: added daily plan history review with `/daily-plan/history` API and `/daily-plan/history` page for per-date hit rate, execution count, and average reviewed return.
- Phase 3 / dashboard pages: expanded daily plan history so each reviewed date includes saved plan item details and the web history page can open per-day symbol/action/outcome rows.
- Phase 3 / dashboard pages: added strategy-level review statistics to daily plan history, separating hit rate and average return by saved strategy.
- Phase 3 / dashboard pages: fixed fixed-panel startup on macOS by launching API/Web through launchctl so localhost:13001 and 127.0.0.1:18082 remain available after the start command exits.
- Phase 3 / dashboard pages: added a local daily plan history seed script and Makefile target to populate sample analytics-only review data for the history dashboard.
- Phase 3 / dashboard pages: reduced `/trading` server-render wait time by shortening non-critical dashboard fetch timeouts and parallelizing primary bars/signals/research requests.
- Phase 2 / strategy signal generation: added `main_wave_trend_v2` as a separate pullback-reclaim main-wave strategy, exposed it through signals API and trading chart controls, and kept the old main-wave strategy unchanged for comparison.
- Phase 2/3 / strategy research: added `/signals/compare` and `/strategy-compare` to compare original main-wave, main-wave v2, and rebound strategy metrics for the same symbol and period.
- Phase 2/3 / strategy research: added a 10-minute in-process TTL cache for `/signals/compare` and surfaced cache status on the strategy comparison page.
- Phase 3 / dashboard pages: added a topbar strategy comparison link on `/trading` that carries the current symbol and period into `/strategy-compare`.
- Phase 3 / dashboard pages: added a strategy comparison action that saves the current best strategy as a confirmed local daily plan item through the existing daily plan API proxy.
- Phase 2 / strategy signal generation: added `main_wave_trend_v3` as a stricter pullback-reclaim main-wave strategy with high-quality entry filtering, early-failure exits, API/UI strategy selection, tests, and risk-adjusted strategy comparison scoring.
- Phase 2 / result report: added real average holding days to paired signal performance, trade details, execution metrics, and strategy comparison so main-wave optimization can evaluate holding time instead of signal-count gaps.
- Phase 2 / strategy signal generation: removed the old main-wave strategy from dashboard/compare entry points, kept `main_wave_trend` as a compatibility alias to V2, and added period-specific main-wave playbooks so 15m/30m/60m use shorter MA structure and super-short exits while day K remains swing-style with holding-time score penalties.
- Phase 2 / strategy optimization research: added a project-local `strategy_optimizer/` workflow that adapts the autoresearch candidate-run-score-leaderboard pattern for research-only strategy ranking with random local-cache stock sampling and reproducible seeds.
- Phase 2 / strategy optimization research: expanded the strategy optimizer from strategy-name ranking to playbook-based research scoring, comparing intraday quick, rebound, and day main-wave candidates under separate holding-time, drawdown, sample-size, win-rate, and return rules.
- Phase 2 / strategy optimization research: connected local sector/news/announcement research scoring to strategy optimizer cases as a small research bonus beside the technical playbook score, keeping ranking research-only and preventing research score from overriding negative backtest performance.
- Phase 2 / strategy optimization research: added research-only entry-structure filters to optimizer candidates so trend strength, volume quality, and chase-distance constraints can be searched without changing strategy defaults or dashboard signals.
- Phase 2 / strategy interface: split the research strategy families by adding `short_quick_v1` as an independent intraday quick strategy for 15m/30m/60m and keeping main-wave strategies focused on swing/main-wave validation.
- Phase 2 / strategy optimization research: changed optimizer reporting to select and report `best_by_period` for 15m, 30m, 60m, and day separately so each K-line level can have its own validated strategy candidate instead of relying on one averaged leaderboard.
- Phase 2 / strategy optimization research: started period-by-period optimization with 60m first, adding 60m-specific short_quick_v1 setup profiles to improve sample count while keeping the candidate research-only and unqualified when return remains negative.
- Phase 2 / strategy optimization research: added MA13/MA34 slope quality filters to `short_quick_v1` and 60m optimizer candidates; random 20-symbol validation improved the best 60m candidate to slightly positive average return while keeping it research-only.
- Phase 2 / strategy optimization research: added a Karpathy-style 60m return local-search optimizer that repeatedly samples `short_quick_v1` parameter candidates, ranks primarily by average return with sample/drawdown/holding penalties, writes the latest optimized 60m candidate, and exposes return-focused leaders separately from risk-adjusted leaders.
- Phase 2 / strategy optimization research: added high-return technical search for 60m `short_quick_v1` by making trailing activation, trailing giveback, and momentum-exit delay searchable; validation showed no random-sample candidate reached average return >= 8% with enough trades, so the 8% target remains unmet instead of being promoted.
- Phase 2 / strategy optimization research: added a success-rate-oriented 60m technical search profile and pullback-to-MA entry filter. The strict 55% win / 1% return / 5-trade target was not met, but a looser 50% win / 1% return / 4-trade candidate was found for research follow-up.
- Phase 2 / strategy optimization research: corrected the intraday optimizer objective to use the requested target return/win-rate/trade-count instead of hardcoded 8%, added MACD/momentum entry filters and breakeven-floor exits, generalized the optimizer to 30m/60m, and found that 60m remains below the strict 55%/1%/5-trade target while 30m is not yet positive enough under the current short_quick_v1 structure.
- Phase 2 / strategy optimization research: continued 30m optimization with main_wave_v3, trend-hold, and breakout-chase searches; added active-trade return scoring, strategy-preserving candidate export, and optional intrabar target-profit validation. Best 30m random-sample result improved to 0.99% active average return but remains below the 5% target and stays research-only.
- Phase 2 / strategy optimization research: added 30m strong-symbol sampling based on local daily momentum, MA20/MA60 position, and volume ratio; added a research-only target/stop/time exit mode for `short_quick_v1`; strong-pool 12000-trial validation reached 2.49% best return leader and 1.42% objective-best return, still below the 5% target.
- Phase 2 / strategy optimization research: added 30m entry-time relative-strength filters against local same-period `000001.SH` context bars, added `--entry-filter-mode relative`, and reran strong-pool relative-only search. Relative-strength search found >5% active-return candidates, but the best 6.13% candidate averaged only 1.0 closed trade, so the stricter 2-trade target remains unmet and the candidate stays research-only.
- Phase 2 / strategy optimization research: added an explicit research-universe cache warmer guarded by `--allow-network`, expanded local `day/30m` cache to 66 AI/robotics/defense/EV/index symbols via Tencent, and reran 30m strong relative-strength optimization on a 16-symbol strong pool. The expanded-sample objective-best candidate reached 2.04% active average return, 4.5 average closed trades, 61.1% win rate, and 100% coverage; the 5% target was not met on the larger sample.
- Phase 2 / strategy optimization research: added a `stable-2pct` 30m optimizer profile, clarified optimizer CLI output to show target-best separately from objective-best, and exported `optimized_30m_stable_2pct_relative_strength`; 500-trial strong-pool relative search found a research-only target candidate at 3.05% active average return, 4.42 average closed trades, 59.29% win rate, and 100% coverage.
- Phase 2 / strategy optimization research: sped up the return optimizer by preloading sampled period bars and the `000001.SH` context once per run, added `--stop-after-targets` for early stopping after enough target candidates, and reran 30m stable validation. A 5000-requested-trial run stopped after 1235 trials with 20 target hits; exported target candidate reached 2.19% active average return, 4.2 average closed trades, 72.19% win rate, 3.58% max drawdown, 2.91 average holding days, and 100% coverage.
- Phase 2 / strategy optimization research: added `validate_return_candidate.py` to validate a fixed return candidate across multiple random seeds without re-optimizing. Current 30m stable candidate passed the 2%/58%/4-trade target on the local strong pool, but failed all-market random validation with 0.11% aggregate average return, 45.37% win rate, 2.43 average closed trades, and 0% target pass rate; the candidate should be treated as a strong-pool-only research setup.
- Phase 2 / strategy optimization research: added an `elite` symbol filter that keeps only the top local daily-strength slice before validating 30m short-quick candidates. The current 30m stable candidate improved from the strong-pool 2.19% average return / 72.19% win rate to elite-pool 2.48% average return / 77.38% win rate, while pool-width testing showed Top 6-15 strength names pass the 2% target and Top 20+ no longer passes.
- Phase 2 / result report: added `rank_elite_pool.py` to generate a research-only 30m elite strength-pool report from local cache, including rank, symbol/name, sector, leader flag, strength score, latest close, 20d momentum, 5d momentum, volume ratio, and human-readable inclusion reasons.
- Phase 3 / dashboard pages: added a research-only `/daily-plan/elite-pool` API and wired the `/daily-plan` page to show the 30m elite candidate pool with rank, score, sector/leader context, and inclusion reasons; the panel links to the 30m `short_quick_v1` chart but does not create plan items or trigger orders.
- Phase 2 / strategy optimization research: optimized the 60m short_quick_v1 candidate using the 30m-style elite/strength-pool approach. The prior 60m success-rate result was about 0.34% average return and failed the 1% target; the new `optimized_60m_elite_15pct_return` candidate reached 2.81% average return, 67.33% win rate, 2.33 average closed trades, 3.57% max drawdown, and 4.20 average holding days on the elite pool. Validation showed elite 2.81% / strong 2.36% / all-market 2.28% aggregate average return, but all-market target pass rate was only 60% and worst average return was 1.40%, so it remains research-only and strength-pool-preferred.
- Phase 2 / strategy optimization research: added a `high-coverage-return` optimizer profile and tested strict 5% intraday targets. 60m did not pass the strict 5% guardrail under sample constraints; best near miss was 4.82% average return with 2.67 average closed trades. 30m elite-pool search exported `optimized_30m_elite_5pct_return` with 5.31% average return, 80.39% win rate, 4.38 average closed trades, 2.30% max drawdown, and 4.16 average holding days. Validation dropped to 3.89% on strong pool and 0.70% on all-market, so the candidate is elite-pool-only research and does not change defaults or execution.
- Phase 2 / strategy optimization research: added `sweep_elite_pool.py` to validate fixed return candidates across ranked elite pool widths. The 30m 5% candidate passes only Top 6 and Top 8 local strength pools; Top 8 is the widest passing pool at 5.31% average return, 80.39% win rate, 4.38 average closed trades, 2.30% max drawdown, and 4.16 average holding days. Top 10 drops to 4.71% and Top 15 drops to 3.89%, so the current candidate is capped at Top 8 research use only.
- Phase 3 / dashboard pages: changed `/daily-plan/elite-pool` and the daily-plan dashboard to default the 30m elite pool to Top 8, label it as the 30m 5% candidate applicable pool, and display the candidate id plus validated return/win-rate metrics while keeping the panel research-only.
- Phase 3 / dashboard pages: added Top 8 elite-pool rows to the daily-plan tomorrow action list as `30m精英池观察`, linking each row to the 30m `short_quick_v1` chart while still requiring manual confirmation before any plan item is saved.
- Phase 3 / dashboard pages: added latest 30m `short_quick_v1` signal checks for Top 8 elite-pool actions. Rows with latest buy signals are labeled `30m买点待确认`; rows without latest buy signals remain `30m精英池观察`, and all still require manual confirmation before saving.
- Phase 3 / dashboard pages: sorted daily-plan action rows so 30m elite-pool buy-trigger rows appear first, existing position/main-wave/short-swing actions stay in the middle, and non-trigger elite observation rows appear after them.
- Phase 3 / dashboard pages: tightened elite-pool buy action filtering so `30m买点待确认` only appears when the latest 30m `short_quick_v1` buy signal time matches the latest available 30m K-line time; stale historical buys now remain `30m精英池观察`.
- Phase 3 / dashboard pages: added trigger price, latest 30m close, and deviation percentage to `30m买点待确认` rows so manual review can judge whether the current price has already chased too far from the signal price.
- Phase 3 / dashboard pages: added a 1.5% chase-risk threshold for fresh elite-pool buy prompts; rows above the threshold are labeled `30m追高风险` and include a `追高风险` marker in the reason text.
- Phase 3 / dashboard pages: sorted daily-plan elite actions so clean `30m买点待确认` rows rank first, `30m追高风险` rows rank second, existing non-elite plan actions rank next, and ordinary elite observations rank last.
- Phase 3 / dashboard pages: changed `30m追高风险` action controls so they hide direct confirm/execution/outcome buttons, show `观察中`, and only allow manual rejection by default.
- 2026-05-09: Phase 3 / dashboard pages: added a risk summary to fresh 30m elite buy prompts showing available cash, single-symbol cap amount from risk settings, and current holding state before manual confirmation.
- 2026-05-09: Phase 3 / dashboard pages: split fresh 30m elite buy risk context into separate display-only chips and kept the trigger reason focused on signal price, latest price, deviation, and chase-risk marker.
- 2026-05-09: Phase 3 / dashboard pages: added display-only suggested amount and 100-share-lot quantity chips to fresh 30m elite buy prompts using Paper cash, risk caps, existing holding value, max order quantity, and latest 30m price.
- 2026-05-09: Phase 3 / dashboard pages: added URL-backed display filters to the daily-plan operation list for all actions, clean 30m buy prompts, chase-risk prompts, and observation rows.
- 2026-05-09: Phase 3 / dashboard pages: added a navigation-only focus link from daily-plan to the first clean 30m buy prompt's trading panel and centralized daily-plan trading href generation.
- 2026-05-09: Phase 3 / dashboard pages: added `focus=buy` visual highlighting on the trading page, including current-strategy markers for non-main-wave strategies and a latest-buy focus notice.
- 2026-05-09: Phase 3 / dashboard pages: added a display-only buy-point checklist to the trading execution rail with signal price, latest deviation, chase-risk state, suggested Paper sizing, and current holding context.
- 2026-05-09: Phase 3 / dashboard pages: hid the Paper execute-latest-signal button when the latest current-strategy buy is marked chase-risk and replaced it with an observation warning.
- 2026-05-09: Phase 3 / dashboard pages: extracted the chase-risk execution-button gate into a pure frontend helper and added a Node-based safety test covering chase-risk buy, sell, clean buy, and missing-checklist cases.
- 2026-05-09: Phase 3 / dashboard pages: wired `npm run test:safety` into `scripts/check_all.sh` before the frontend build and clarified `make check` help text.
- 2026-05-09: Phase 3 / dashboard pages: moved the frontend buy chase-risk threshold into a shared trading policy module, imported it in daily-plan and trading pages, and added a safety test locking the current 1.5% value.
- 2026-05-09: Phase 3 / dashboard pages: moved suggested buy sizing into the shared frontend trading policy module, reused it in daily-plan and trading buy-checklist views, and added safety tests for risk caps, existing holding, max order quantity, and missing price.
- 2026-05-09: Phase 3 / dashboard pages: moved the trading buy-point checklist from the order ticket tab to a pinned panel near the top of the execution rail while keeping it display-only.
- 2026-05-09: Phase 3 / dashboard pages: compacted the pinned trading buy-point checklist with denser status labels, tighter spacing, and flexible chip layout to reduce execution-rail space usage.
- 2026-05-09: Phase 3 / dashboard pages: restored the default trading dashboard to行情/K线/买卖点优先 by moving the buy-point checklist back inside the 下单 tab instead of pinning it above the default 盘口 view.
- 2026-05-10: Phase 2 / strategy optimization research: added period-level return targets requiring 60m and day strategies to exceed the 30m target, including holding-time limits; reran 60m/day high-target searches and kept them unpromoted because neither met the stricter return/sample/holding guardrails.
- 2026-05-10: Phase 2 / strategy optimization research: fixed day high-target optimizer strategy selection so V2/V3 are evaluated explicitly, then reran day V2; the best run reached 10.74% average return but only 0.625 average closed trades, so it remains unqualified and unpromoted.
- 2026-05-10: Phase 2 / strategy optimization research: added a `sample-high-return` optimizer profile for 60m short_quick_v1 to raise trade frequency while keeping the 6.5% return target unchanged; validation improved average closed trades to 3.33 and win rate to 71.67%, but average return was only 4.17% and holding time 6.72 days, so it remains unqualified and unpromoted.

- 2026-05-10: Phase 2 / strategy optimization research: added 60m `exit-tight` and `momentum-burst` optimizer profiles to test faster exits and stronger volume-breakout entries. Validation did not meet the 6.5%/sample/holding guardrails (`exit-tight` best 1.34%, `momentum-burst` best 0.79%), so both remain failed research configurations and are not promoted.

- 2026-05-10: Phase 2 / strategy optimization research: added optimizer-only market regime entry filters using local `000001.SH` context MA bias plus relative/index momentum. A 60m sample-high-return market-filter search reached 4.02% average return but only 1.0 average closed trade and 7.69 average holding days, so it remains unqualified and unpromoted.

- 2026-05-10: Phase 2 / strategy optimization research: added optional `short_quick_v1` breakout-retest entry parameters and wired them into the return optimizer. A 60m sample-high-return search with retest enabled produced only 0.20% average return, 38.89% win rate, 3.17 average closed trades, and 3.06 average holding days, so the structure remains unqualified and unpromoted.

- 2026-05-10: Phase 2 / strategy optimization research: added optional `short_quick_v1` ignition-continuation filters that aggregate completed intraday bars into prior-session volume/price ignition checks, plus a dedicated optimizer profile. The best 60m run reached 4.87% average return, 75.00% win rate, and 2.52 average holding days, but only 0.5 average closed trades, so it remains unqualified and unpromoted.

- 2026-05-10: Phase 2 / strategy optimization research: added a research-only daily ignition candidate pool scanner and `--symbol-filter ignition` for return optimization. Current local 60m ignition pool found 4 symbols; validation reached 10.00% average return and 100.00% win rate but only 0.25 average closed trades, so it remains unqualified and sample-limited.
- 2026-05-10: Phase 2 / strategy optimization research: changed the daily ignition pool from latest-day-only to a rolling 5-day strongest ignition scan and reused the same rolling rule in `--symbol-filter ignition`. The local 60m ignition pool expanded from 4 to 11 symbols, but 60m validation still averaged only 0.36 closed trades with 4.98% average return and 75.00% win rate, so it remains sample-limited and unpromoted.
- 2026-05-10: Phase 2 / strategy optimization research: added an `ignition-relaxed` 60m optimizer profile that lets the rolling ignition pool select strong symbols while widening 60m continuation triggers. Validation on the rolling ignition pool failed with -0.25% average return, 25.00% win rate, and 0.27 average closed trades, so relaxed continuation is not promoted.
- 2026-05-10: Phase 2 / strategy optimization research: switched rolling ignition pool validation from 60m to 30m using `ignition-relaxed`. The 30m ignition pool had 30 symbols and solved sample count with 4.67 average closed trades and 1.82 average holding days, but average return was only 0.18% with 43.01% win rate, so it remains unqualified and needs tighter entry/exit optimization.
- 2026-05-10: Phase 2 / strategy optimization research: added an `ignition-quality` 30m optimizer profile that keeps rolling ignition pool selection while tightening volume, consolidation, stop, and continuation quality. Validation improved 30m average return from 0.18% to 0.54%, but average closed trades dropped to 2.93 with 50.21% win rate, so it remains below the 5%/4-trade/55% target and unpromoted.
- 2026-05-10: Phase 2 / strategy optimization research: added an `ignition-balanced` 30m optimizer profile between relaxed and quality. Validation restored sample count to 4.77 average closed trades and 2.00 average holding days, but average return was only 0.21% with 42.78% win rate, so it remains unqualified and confirms that parameter balancing alone is insufficient.
- 2026-05-10: Phase 2 / strategy optimization research: revalidated `optimized_30m_elite_5pct_return` with the current code. The 30m candidate still passes only the narrow elite pool (`Top 6` 5.74%, `Top 8` 5.31%, 80.39% win rate, 4.38 average closed trades, 4.16 average holding days); `Top 10+` drops below the 5% return target, so the next optimization target is to preserve 30m >=5% while expanding coverage beyond Top 8.
- 2026-05-11: Phase 2 / strategy optimization research: added `tune_elite_candidate.py` to locally mutate an already validated elite-pool return candidate against a fixed pool width. The 30m elite candidate was expanded from Top 8 to Top 12: `optimized_30m_elite_top12_candidate` validates at Top 12 with 5.24% average return, 82.98% win rate, 4.08 average closed trades, 3.02% max drawdown, and 4.66 average holding days; Top 15 remains below target at 4.46%, so the candidate is research-only and not a dashboard/default execution change.
- 2026-05-12: Phase 2 / strategy optimization research: attempted to expand the 30m elite strategy from Top 12 to Top 15, but no candidate met the 5% target (`best_average_return` 3.46%, 73.74% win rate, 4.93 average closed trades). Added `export_elite_pool.py` to generate and validate the current daily-strength-ranked Top 12 pool for `optimized_30m_elite_top12_candidate`; current Top 12 validates at 5.24% average return, 82.98% win rate, 4.08 average closed trades, 3.02% max drawdown, and 4.66 average holding days. This remains research-only.
- 2026-05-12: Phase 2/3 / daily plan integration: switched the daily-plan elite pool from the old 30m Top 8 candidate to `optimized_30m_elite_top12_candidate`, defaulting `/daily-plan/elite-pool` and the daily-plan page to Top 12. The pool is dynamically ranked from the latest local daily-bar cache, so it refreshes after market data cache updates; it remains research-only and does not automate orders.
- 2026-05-12: Phase 2/3 / daily plan integration: added a daily-plan refresh action that confirms before network refresh, warms all monitored symbols for `day` and `30m` through existing cache-warm safety gates, then refreshes the page so the dynamic Top 12 elite pool is re-ranked from the latest local cache. Added Next.js proxy routes for data status and cache status; this remains research-only and does not automate Paper, QMT, or live orders.
- 2026-05-12: Phase 2 / strategy optimization research: tested whether 60m can follow the 30m Top12 elite-pool standard with a higher target. Directly tuning `optimized_30m_elite_top12_candidate` on 60m Top12 failed (best 0.88% average return, 48.89% win rate, 3.50 average closed trades). Independent 60m `high-return` search reached 6.41% but only 1.17 average closed trades; `sample-high-return` improved sample to 1.83 trades but only 3.69% return and 6.86 holding days. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added a `60m-confirmed-swing` optimizer profile for independent 60m structure research with stronger trend/volume confirmation, higher target exits, and optional ignition context. Validation did not meet promotion guardrails: elite/market search reached 11.00% average return but only 0.33 average closed trades; strong/relative search also reached 11.00% but only 0.125 average closed trades. The profile remains research-only and no 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added a `60m-sample-swing` optimizer profile to loosen 60m triggers while preserving >=6.5% target exits and risk controls. Validation still failed: strong/relative search reached only 1.30% average return with 0.375 average closed trades, and all/any search reached 2.63% with 0.227 average closed trades. No 60m candidate was promoted; next work should change the 60m signal structure rather than only widening parameter ranges.
- 2026-05-12: Phase 2 / strategy optimization research: added a dedicated `swing_pullback_60m` strategy using daily trend context, 60m pullback to MA34/MA77, MACD recovery, and managed exits, plus a baseline candidate and tuner. Validation improved 60m quality but still missed promotion guardrails: Top12 tuning reached 4.80% average return, 76.11% win rate, 1.25 average closed trades, 1.87% max drawdown, and 4.22 average holding days; Top20 reached 4.23% return and 1.08 trades. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: extended `swing_pullback_60m` with tunable daily trend mode, MA77/MA99 ratio, MA77 slope, pullback lookback, and MACD floor. Wider structural tuning did not improve 60m promotion metrics: Top12 best reached 5.40% average return but only 50.00% win rate, 0.17 average closed trades, and 9.98 average holding days; Top8 matched 5.40% with 0.25 trades. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added time-stop, profit-after-time, and MACD weakness exits to `swing_pullback_60m`, and included those exits in the tuner. This fixed the 60m sample/holding problem but not return quality: Top12 best reached 2.26% average return, 55.95% win rate, 2.00 average closed trades, 2.65% max drawdown, and 3.09 average holding days; Top8 reached 0.88% with 2.125 trades. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added `high-return-exit` and `sample-return-exit` tuner profiles for `swing_pullback_60m` to combine stricter high-return entries with fast exits. High-return-exit reached 4.75% average return but only 0.33 average closed trades. Sample-return-exit reached 2.42 average closed trades but only 1.79% average return and 46.22% win rate. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / report tooling: added a research-only IPO subscription report builder with six-dimension analysis for valuation, growth, profit quality, competitiveness, break-risk, and funding. Added tests for PE-gap explanation and missing-quality-data risk flags. This does not place orders or enable any live trading behavior.
- 2026-05-12: Phase 2 / report tooling: added research-only IPO report bot delivery. `/research/ipo/report` returns the full six-dimension IPO Markdown report, and `/research/ipo/send` posts the same Markdown to a configured webhook provider. If `REPORT_BOT_WEBHOOK_URL` is empty, the send endpoint returns `not_configured` without network access. Added tests for full report API output and safe unconfigured bot behavior.
- 2026-05-12: Phase 2 / strategy optimization research: added a `60m-relative-continuation` optimizer profile for `short_quick_v1`, combining breakout-retest entries, relative-strength filters, and fast exits. Strong-pool validation reached only 3.49% average return with 1.00 average closed trades; elite-pool validation reached 0.75% average return with 1.50 average closed trades. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added a research-only 60m ultra-short stock pool ranker using daily trend strength, 60m momentum, 60m volume ratio, close position, relative strength versus 000001.SH, and sector-leader bonus. The current local cache produced 11 ranked symbols, led by 688256.SH. Wiring this pool into `optimize_60m_return --symbol-filter ultra60` improved selection focus but still failed promotion: best `60m-relative-continuation` run reached 2.05% average return with 0.83 average closed trades. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added `60m-frequency` optimizer profile plus `loose` entry-filter mode to test whether 60m ultra-short candidates were failing from too few triggers. On the `ultra60` pool, strict filters reached only 0.60% average return with 0.67 average closed trades; loose filters lifted average closed trades to 8.00 and win rate to 62.33%, but average return was only 0.26% with 8.92% max drawdown. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added `quality` entry-filter mode for 60m high-frequency research, using trend strength, volume ratio, chase distance, quality score, and optional relative strength filters. On the ultra60 pool, `60m-frequency + quality` did not meet promotion targets: best objective row reached 0.11% average return with 5.00 average trades, while the best positive-return quality row reached 1.19% return, 60.83% win rate, 3.17 trades, 3.90% max drawdown, and 2.74 average holding days. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added a research-only `runner` exit mode to `short_quick_v1` and a `60m-runner-exit` optimizer profile to test whether strong 60m trades should be held longer while keeping protective stops. On the ultra60 pool with quality filters, validation did not meet targets: best average return was 2.58%, win rate 66.67%, average closed trades 1.17, max drawdown 1.75%, and average holding 5.63 days. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added a `60m-frequency-runner` optimizer profile combining high-frequency 60m entries with controlled runner exits. Validation on the ultra60 pool with quality filters solved sample count but not expectancy: best average return was 0.60%, win rate 55.14%, average closed trades 5.67, max drawdown 3.98%, and average holding 2.95 days. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: tightened the research-only `ultra60` pool with 60m continuation gates: positive 12-bar momentum, relative strength not weaker than index by more than 0.5%, positive-bar ratio at least 58%, MA5/MA13 alignment, and pullback within 3% of the recent 12-bar high. The local pool compressed from 11 symbols to 4 (`688256.SH`, `002371.SZ`, `002747.SZ`, `300124.SZ`). Validation with `60m-frequency-runner + quality` improved average return from 0.60% to 1.15%, with 67.08% win rate, 5.75 average closed trades, 3.39% max drawdown, and 3.51 average holding days, but it remains below the 6.5% target. No 60m candidate was promoted.
- 2026-05-12: Phase 2 / strategy optimization research: added an optional `secondary_start` entry path to `short_quick_v1` and a `60m-secondary-start` optimizer profile for 60m pullback/restart research. Validation on the strict ultra60 continuation pool did not meet targets: best average return was 0.69%, win rate 33.33%, average closed trades 1.25, max drawdown 3.51%, and average holding 2.06 days. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added `diagnose_60m_entry_families.py` to compare 60m entry families on the strict ultra60 pool with the same runner exit and quality filter. Current diagnostic ranks `pullback_reclaim` best, but still weak: 0.83% average return, 47.62% win rate, 5.75 average closed trades, 4.29% max drawdown, and 3.96 average holding days. Other families are close (`secondary_start` 0.67%, `breakout_continuation` 0.64%, `breakout_retest` 0.49%), so no 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added a dedicated `60m-pullback-reclaim` optimizer profile focused on MA pullback/reclaim entries with controlled stops and runner/managed exits. Validation on the strict ultra60 pool improved the family from 0.83% to 1.18% average return, with 68.96% win rate, 5.75 average closed trades, 3.33% max drawdown, and 3.23 average holding days, but it remains far below the 6.5% target. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added sector-synchronization gating to the research-only `ultra60` pool. A symbol now needs its sector to have at least two 60m continuation-qualified members and positive average 12-bar sector momentum before entering the pool. Current local pool remains 4 symbols across AI and robotics sector sync groups. Validation with `60m-pullback-reclaim + quality` improved average return only from 1.18% to 1.21%, with 64.58% win rate, 6.25 average closed trades, 3.79% max drawdown, and 3.06 average holding days. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added a `60m-pullback-risk-control` optimizer profile to test tighter stops, faster breakeven, earlier trailing exits, and shorter max holding for the 60m pullback-reclaim family. Validation worsened materially: best average return dropped to 0.35%, win rate 52.92%, average closed trades 6.50, max drawdown 5.44%, and average holding 2.28 days. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added a `60m-pullback-profit-runner` optimizer profile to let 60m pullback-reclaim winners run with higher targets, delayed trailing, and longer runner holds. Validation improved best average return slightly to 1.35% and lowered max drawdown to 2.61%, but average closed trades fell to 1.25 and win rate to 33.33%, so it remains below the 60m target/sample guardrails. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added a new research-only `main_wave_start_60m` strategy for 60m main-wave launch detection using compressed-base breakout, MA7/13/34 alignment, volume expansion, MACD expansion, and trend-following exits. First optimization on the sector-synced ultra60 pool found high payoff but too little sample: best average return 9.62%, win rate 100.00%, average closed trades 0.25, max drawdown 0.00%, and average holding 7.00 days. It is not promoted because it fails sample and holding guardrails.
- 2026-05-13: Phase 2 / strategy optimization research: widened `main_wave_start_60m` triggers with MA-alignment tolerance, configurable close-position threshold, and a `60m-main-wave-start-wide` optimizer path. Wide validation still found high payoff but not enough sample: best average return 8.00%, win rate 100.00%, average closed trades 0.25, max drawdown 0.00%, and average holding 4.00 days. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added a research-only `mainwave60` stock pool for 60m main-wave launch setups, ranking local-cache symbols by daily strength, 60m compression, near-breakout position, MA alignment, and relative strength. Current local pool expanded the main-wave search universe to 9 setup symbols, but `main_wave_start_60m + 60m-main-wave-start-wide + quality` validation still failed promotion at 0.07% average return, 36.46% win rate, 3.00 average closed trades, 5.35% max drawdown, and 3.87 average holding days. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: rewrote `main_wave_start_60m` entry logic from first-breakout buying to breakout-retest-confirmation buying, with tunable confirmation lookback, retest tolerance, failed-retest threshold, and confirmation breakout percentage. Validation on the `mainwave60` pool restored payoff but was too sparse: best average return 11.00%, win rate 100.00%, average closed trades 0.125, max drawdown 0.00%, and average holding 3.00 days. No 60m candidate was promoted.
- 2026-05-13: Phase 2 / strategy optimization research: added optional semi-confirmation to `main_wave_start_60m`, allowing a breakout that holds above the platform without a deep retest while still rejecting failed retests. The optimizer now searches `semi_confirmation_enabled` and minimum hold-above-breakout bars. Validation on the `mainwave60` pool did not improve sample count: best average return stayed 11.00%, win rate 100.00%, average closed trades 0.125, max drawdown 0.00%, and average holding 3.00 days. No 60m candidate was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added `diagnose_60m_main_wave_gates.py` to measure 60m main-wave entry attrition across raw breakout, confirmation, volume, trend, slope, MACD, close-position, and quality entry-filter gates. On the current `mainwave60` local pool, strategy-level entry candidates reached 45, but the shared quality `entry_filters` reduced them to 2, only 4.44% pass-through. The largest bottleneck is the final quality filter, followed by raw breakout frequency and volume confirmation.
- 2026-05-14: Phase 2 / strategy optimization research: added a `mainwave` entry-filter mode for 60m main-wave optimization that removes the shared `min_quality_score` gate and uses looser trend, volume, chase, and relative-strength thresholds. Validation on the `mainwave60` pool still failed promotion: best average return stayed 11.00%, win rate 100.00%, average closed trades 0.125, max drawdown 0.00%, and average holding 3.00 days. The failure is now attributed to optimizer objective preference for sparse high-payoff cases rather than only filter thresholds.
- 2026-05-14: Phase 2 / strategy optimization research: made the 60m return optimizer objective more sample-aware by increasing closed-trade and active-case coverage penalties. Revalidating `main_wave_start_60m` on the `mainwave60` pool with the `mainwave` entry filter no longer ranked sparse 11%/0.125-trade candidates first; the best ranked candidate had 100% coverage, 4.875 average closed trades, 0.95% average return, 44.52% win rate, 4.41% max drawdown, and 3.62 average holding days. No 60m candidate was promoted; the next bottleneck is trade expectancy/win rate, not sample count.
- 2026-05-14: Phase 2 / strategy optimization research: added optional early-failure exits to `main_wave_start_60m` plus sample-scaled optimizer scoring and profit-factor capping. Revalidation on the `mainwave60` pool improved the best sample-aware 60m main-wave result from 0.95% to 2.42% average return, with 67.50% win rate, 2.375 average closed trades, 100% coverage, 2.23% max drawdown, and 3.88 average holding days. It still fails the 6.5% target and no candidate was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added optional profit-lock exits to `main_wave_start_60m` to protect gains after a configured peak return. Revalidation on the `mainwave60` pool with sample-aware scoring improved the best result slightly from 2.42% to 2.60% average return, with 44.05% win rate, 2.0 average closed trades, 87.5% coverage, 3.56% max drawdown, and 3.41 average holding days. The best candidate did not enable profit lock, so no 60m candidate was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a research-only `mainwave_regime` entry-filter mode for `main_wave_start_60m`, requiring non-negative relative strength plus index/context momentum and MA-bias gates. Validation on the `mainwave60` pool did not meet promotion guardrails: best average return reached 5.41% with 83.33% win rate, but average closed trades was only 0.75 and qualified cases were 0, so the generated candidate was removed and no 60m strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added an optional continuation-entry branch to `main_wave_start_60m` for shallow-pause secondary breakouts after a compressed platform breakout. Validation on the `mainwave60` pool improved average closed trades to 2.25 with full case coverage, but average return was only 1.46%, win rate 54.17%, max drawdown 3.04%, and qualified cases 0, so the generated candidate was removed and no 60m strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a research-only `daily60` symbol filter that ranks symbols by daily strength first and lets `main_wave_start_60m` handle 60m entries. Validation on this daily-strength-first 60m pool did not meet promotion guardrails: best ranked candidate reached 1.97% average return, 38.10% win rate, 2.125 average closed trades, 87.5% coverage, 2.37% max drawdown, and 2.35 average holding days. The generated candidate was removed and no 60m strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added optional 60m reversal-confirmation gates to `swing_pullback_60m` and wired `swing_pullback_60m` into the return optimizer with a new `60m-reversal-pullback` profile. Validation on the `daily60` pool improved the best ranked 60m result to 3.16% average return, 76.79% win rate, 2.25 average closed trades, 87.5% coverage, 2.34% max drawdown, and 2.82 average holding days, but it still missed the 6.5% target; the generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a high-payoff `60m-reversal-runner` optimizer profile for `swing_pullback_60m`, requiring reversal confirmation while searching higher targets, stronger daily trend, and wider runner exits. Validation on the `daily60` pool improved best average return only from 3.16% to 3.61%, but closed trades fell to 1.75 with 62.5% coverage, so it failed the 2-trade/6.5% guardrails; the generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a `60m-reversal-balanced-runner` profile between the reversal-pullback and reversal-runner profiles. Validation on the `daily60` pool restored sample count to 2.125 average closed trades and 87.5% coverage, but average return fell to 2.80% with 58.84% win rate, 2.07% max drawdown, and 2.64 average holding days. The generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a research-only `catalyst` entry-filter mode requiring positive relative strength versus 000001.SH, non-weak index context, trend distance, volume, and chase gates. Validation with `swing_pullback_60m + 60m-reversal-pullback + daily60 + catalyst` worsened results to 1.30% average return, 54.17% win rate, 1.75 average closed trades, 75% coverage, 1.74% max drawdown, and 1.62 average holding days. The generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a `daily60rs` research-only stock pool that ranks daily-strength symbols by 60m relative strength versus 000001.SH before entry, instead of applying relative strength as a hard entry filter. Validation with `swing_pullback_60m + 60m-reversal-pullback + daily60rs + mainwave` improved best average return to 5.26% with 65.71% win rate, but closed trades were only 1.625 with 62.5% coverage, so it failed sample guardrails; the generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a broader `daily60rswide` pool that keeps relative-strength ranking but relaxes weak-symbol cutoffs and raises pool coverage. Validation with `swing_pullback_60m + 60m-reversal-pullback + daily60rswide` restored sample count to 2.30 average closed trades and 70% coverage, but average return fell to 2.56% with 51.09% win rate, 3.86% max drawdown, and 3.16 average holding days. The generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: adjusted the 60m optimizer objective to apply a medium closed-trade shortfall penalty so `daily60rs` searches prefer near-target return with better sample coverage. Revalidation with `swing_pullback_60m + 60m-reversal-pullback + daily60rs` ranked a 3.56% average-return candidate with 60.83% win rate, 1.875 average closed trades, 62.5% coverage, 2.89% max drawdown, and 2.97 average holding days. It still failed the 2-trade/6.5% guardrails; the generated candidate was removed and no strategy was promoted.
- 2026-05-14: Phase 2 / strategy optimization research: added a second `reclaim` setup family to `swing_pullback_60m` and a `60m-reversal-combo` optimizer profile to combine pullback/reversal entries with MA13/MA34 reclaim entries. Validation on `daily60rs + mainwave` did not improve the 60m target: best average return was 1.99%, win rate 50.00%, 2.50 average closed trades, 62.5% coverage, 4.03% max drawdown, and 2.82 average holding days. The generated candidate was removed and no 60m strategy was promoted.
- 2026-05-15: Phase 2 / strategy optimization research: added a research-only `daily60rsfocus` symbol filter that narrows the 60m pool to daily-strength names with positive 60m relative strength versus 000001.SH and a recent high-level pullback/rebound shape. Validation with `swing_pullback_60m + 60m-reversal-pullback + mainwave` failed promotion: best average return was 2.26%, win rate 58.73%, 1.833 average closed trades, 50% coverage, 3.11% max drawdown, and 2.88 average holding days. The generated candidate was removed and no 60m strategy was promoted.
- 2026-05-15: Phase 2 / strategy optimization research: added a research-only `volume_retest_60m` strategy for 60m volume breakout, secondary retest hold, and restart confirmation, plus a `60m-volume-retest` optimizer profile. Validation on `daily60rs + mainwave` solved coverage but failed return: best average return was 0.91%, win rate 56.25%, 2.625 average closed trades, 100% coverage, 2.62% max drawdown, and 3.29 average holding days. The generated candidate was removed and no 60m strategy was promoted.
- 2026-05-15: Phase 2 / strategy optimization research: added `diagnose_60m_return_distribution.py` to analyze optimizer-best 60m trades by max favorable excursion, max adverse excursion, exit efficiency, and exit reason. Running it on the current `volume_retest_60m` best row found 21 trades, 57.14% win rate, 0.47% trade-level average return, 3.29% average MFE, -3.27% average MAE, 12 no-follow-through trades, 12 deep-adverse trades, and time-stop as the most common exit. Primary diagnosis: entry has weak follow-through and high adverse excursion, so the next optimization should tighten restart quality/entry timing before exit tuning.
- 2026-05-15: Phase 2 / strategy optimization research: tightened `volume_retest_60m` entry quality with restart body strength, retest rebound, and post-breakout close-hold gates, and added these parameters to the 60m optimizer. Revalidation improved best average return from 0.91% to 1.44% and win rate from 56.25% to 60.42%, but average closed trades fell to 1.875 and no cases qualified. Distribution diagnosis still showed weak follow-through and high adverse excursion: 15 trades, 1.14% trade-level average return, 3.76% average MFE, -3.13% average MAE, 7 no-follow-through trades, and 10 deep-adverse trades. The generated candidate was removed and no 60m strategy was promoted.
- 2026-05-15: Phase 2 / strategy optimization research: added a research-only `daily60rssync` symbol filter for market/sector synchronization and 60m trend acceleration before `volume_retest_60m` entries. The filter requires non-weak 000001.SH 60m context, same-sector synchronized accelerated members, and positive 6/12/24-bar acceleration. Validation improved best `volume_retest_60m` average return from 1.44% to 1.93% and restored average closed trades to 2.0, but win rate was only 50.00%, qualified cases remained 0, and distribution diagnosis still showed weak follow-through plus high adverse excursion: 10 trades, 0.69% trade-level average return, 4.58% average MFE, -2.98% average MAE, 6 no-follow-through trades, and 6 deep-adverse trades. The generated candidate was removed and no 60m strategy was promoted.
- 2026-05-15: Phase 2 / strategy optimization research: added a research-only `rank_multi_timeframe_early_pool.py` scanner for the user's multi-timeframe observation: week/day direction, 15m or 5m stabilization, and 60m confirmation. The scanner scores daily direction, small-timeframe MA reclaim/MACD recovery, and 60m non-weak confirmation without changing dashboard defaults or trading execution. Running it on the current local cache produced 0 candidates because the available 5m/15m cache is sparse and/or no symbol currently passes the small-timeframe stabilization gate. This establishes the multi-timeframe framework, but it needs broader 5m/15m cache coverage before validation.
- 2026-05-15: Phase 2 / strategy optimization research: added `warm_multi_timeframe_cache.py` to check 5m/15m cache coverage and explicitly warm missing minute caches for the multi-timeframe early-warning framework. The tool is research-only and does not call the network unless `--allow-network` is passed. A dry run on the 66-symbol AI/robotics/defense/EV universe found only 12 symbols ready for both 5m and 15m, with 54 symbols missing each period, confirming that current 0-candidate scans are primarily blocked by sparse small-timeframe cache coverage.
- 2026-05-16: Phase 2 / strategy optimization research: explicitly warmed 5m/15m Tencent minute cache for the 66-symbol AI/robotics/defense/EV research universe, raising both periods from 12/66 ready to 66/66 ready. After warming, `rank_multi_timeframe_early_pool.py` still produced 0 candidates because it always preferred 15m when present, while the current early stabilization appears first on 5m. Updated the scanner to score both 5m and 15m and select the best small timeframe. The pool now returns 12 research-only candidates, led by `603986.SH` at score 80.0, with all current candidates using 5m as the early-warning period.
- 2026-05-16: Phase 2 / strategy optimization research: added `validate_multi_timeframe_early_pool.py` to validate the 12-symbol multi-timeframe early-warning pool across 30m short-quick, 60m main-wave-start, and day main-wave-v3 presets using local cache only. Current results do not qualify for trading: 30m average return -0.15% with 33.57% win rate and 4.5 closed trades; 60m average return 2.12% with 40.00% win rate and only 0.4167 closed trades; day average return -0.10% with 37.92% win rate and 1.5833 closed trades. The pool is useful as an observation/research pool, not an executable strategy yet.
- 2026-05-16: Phase 2 / strategy optimization research: added a research-only `multi_timeframe_early_5m` signal strategy that turns 5m early stabilization into explicit buy/sell signals: MA7/MA13 reclaim after compression, MACD recovery, volume floor, stop loss, trailing stop, early-failure exit, and time stop. Wired it into strategy validation and the multi-timeframe validation script. On the current 12-symbol pool, 5m validation produced enough samples but not enough edge: 0.11% average return, 39.54% win rate, and 11.25 average closed trades. The next bottleneck is entry quality/false positives, not sample count.
- 2026-05-16: Phase 2 / strategy optimization research: added a generic same-symbol higher-period entry filter to `strategy_validator`, then required the 5m early-start validation to pass 60m confirmation: latest 60m close above MA13 and 12-bar 60m momentum not weaker than -2%. Explicitly warmed Tencent 60m cache for the 66-symbol research universe, raising 60m coverage from 23/66 to 66/66. The filter reduced 5m average closed trades from 11.25 to 6.5833 but did not improve expectancy: average return moved from 0.11% to -0.09% and win rate was 34.23%. The 60m preset itself improved sample count to 5.6667 closed trades but still reached only 0.99% average return and 42.63% win rate.
- 2026-05-16: Phase 2 / strategy optimization research: added configurable platform-breakout quality gates to `multi_timeframe_early_5m`: breakout lookback, minimum breakout percentage, required platform breakout, and minimum close position. The 5m validation preset now tests MA reclaim plus 60m confirmation plus platform breakout and volume >= 1.05x. Current validation worsened versus 60m-confirm-only: average return -0.24%, win rate 26.14%, and average closed trades 3.8333. This suggests simple 5m platform breakout is too late or too selective for the current pool and should not be promoted.
- 2026-05-16: Phase 2 / strategy optimization research: added a configurable breakout-retest entry gate to `multi_timeframe_early_5m`, requiring a recent 5m platform breakout, later retest that holds the breakout level, and a rebound before buying. The validation preset switched from chasing the breakout bar to retest confirmation. Current validation worsened again: 5m average return -0.59%, win rate 21.43%, and average closed trades 0.8333. The retest gate is useful as research instrumentation, but it is too sparse and still negative on the current pool.
- 2026-05-16: Phase 2 / strategy optimization research: added sector/index synchronization support to `strategy_validator` entry filters. The 5m validation preset now requires index context not weak, symbol relative strength versus index not weak, same-symbol 60m confirmation, and at least one same-sector peer with positive 5m momentum. Also excluded market indices from the multi-timeframe trading candidate pool and expanded sector membership for AI, robotics, and defense names. Regenerating the pool produced 9 stock candidates led by `603986.SH`; validation still failed: 5m average return -0.92%, win rate 0.00%, and 0.5556 average closed trades. 60m improved slightly to 1.23% average return with 4.8889 trades, and day improved to 0.12% average return with 2.0 trades, but neither qualifies.
- 2026-05-16: Phase 2 / strategy optimization research: added `tune_5m_exit_payoff.py` to sweep 5m early-start exit/payoff parameters while keeping the current entry and synchronization filters fixed. The script defaults to a bounded quick sweep (`--max-trials 120`) to avoid long local runs. The first 120-trial sweep found no qualified exit structure: best average return was 0.18%, win rate 50.00%, average closed trades 0.6667, and target count 0. The best rows all used very fast exits (`target_pct=1.2%`, `stop_loss_pct=0.6%`, `trailing_activation_pct=0.8%`, `trailing_giveback_pct=0.4%`), but sample count remained too sparse.
- 2026-05-16: Phase 2 / strategy optimization research: added `tune_60m_multitimeframe_pool.py` to focus 60m tuning on the positive rows from the multi-timeframe early pool. The first bounded 96-trial sweep selected `603986.SH`, `002008.SZ`, `600150.SH`, `300223.SZ`, `600699.SH`, and `002025.SZ` as the positive baseline pool. Best result improved sample coverage but still failed the 60m target: 1.43% average return, 41.96% win rate, 7.5 average closed trades, 4.37% max drawdown, and 2.26 average holding days. The bottleneck is win rate/edge, not sample count.
- 2026-05-16: Phase 2 / strategy optimization research: extended `diagnose_60m_return_distribution.py` to diagnose the research-only multi-timeframe 60m tuning artifact. Running it on `60m_multitimeframe_pool_tuning.json` produced 29 trades, 44.83% win rate, 1.64% trade-level average return, 5.12% average MFE, -3.75% average MAE, negative exit efficiency, 12 no-follow-through trades, 16 deep-adverse trades, and primary diagnosis `exit_gives_back_too_much_profit`. The 60m setup still must not be promoted; the next technical bottleneck is entry timing plus protective exit design.
- 2026-05-16: Phase 2 / strategy optimization research: changed `main_wave_start_60m` profit protection to use intrabar high for peak-return detection, added `tune_60m_protective_exit.py`, and swept representative protective exits for the current multi-timeframe 60m best row. Validation still failed promotion: best average return was 1.40%, win rate 41.11%, average closed trades 4.8333, max drawdown 2.68%, average holding 2.07 days, and target count 0. Trade-path diagnosis improved trade-level average return to 1.81% and win rate to 48.28%, but still showed negative exit efficiency and 16 deep-adverse trades, so protective exits alone are insufficient.
- 2026-05-16: Phase 2 / strategy optimization research: added `min_retest_rebound_pct` to `main_wave_start_60m` so 60m entries can require rebound after retest before buying, wired it into strategy validation and main-wave gate diagnostics, and added `tune_60m_entry_confirmation.py` for focused entry-confirmation sweeps. On the current multi-timeframe 60m pool, entry confirmation improved the best result to 2.04% average return, 59.03% win rate, 3.1667 average closed trades, 1.12% max drawdown, and 1.84 average holding days. Reapplying protective-exit tuning on that entry raised best average return to 2.91% with the same 59.03% win rate and 3.1667 trades, but still missed the 6.5% 60m target. No strategy was promoted.
- 2026-05-16: Phase 2 / strategy optimization research: added `tune_60m_sector_strength_pool.py` to test the current best 60m entry-confirmation/protective-exit strategy on a broader sector-strength pool from the AI, robotics, defense, and EV research universe. The pool ranks symbols by daily momentum, 60m momentum, 60m volume, leadership, and sector synchronization. Validation showed expansion worsens results: Top6 reached only 1.65% average return, 37.50% win rate, and 1.3333 closed trades; Top12 fell to 0.54% average return and 25.00% win rate; Top18 fell to 0.06% average return and 21.53% win rate. No strategy was promoted.
- 2026-05-17: Phase 2 / strategy optimization research: added `classify_60m_symbol_fit.py` to classify per-symbol fit for the current best 60m entry-confirmation/protective-exit strategy. The classifier excludes market indices, labels symbols as `fit` / `watch` / `reject` / `no_signal`, and separately validates fit and watch pools. Current local run found fit symbols `002008.SZ`, `002025.SZ`, and `300395.SZ`; the fit pool reached 3.59% average return, 73.61% win rate, 4.6667 average closed trades, 1.46% max drawdown, and 1.48 average holding days. This improves quality versus broad sector pools but still misses the 6.5% 60m target, so no strategy was promoted.
- 2026-05-17: Phase 2 / strategy optimization research: added `tune_60m_fit_runner_exit.py` to tune runner exits only on the per-symbol 60m fit pool (`002008.SZ`, `002025.SZ`, `300395.SZ`). The best fit-pool runner result reached the 60m research target: 6.61% average return, 73.61% win rate, 4.6667 average closed trades, 1.69% max drawdown, and 3.06 average holding days, with target met. Trade-path diagnosis showed 14 trades, 78.57% win rate, 7.93% trade-level average return, 12.14% median return, and 7 target exits at 14.8%. This remains research-only because it is optimized on a narrow fit pool and still needs out-of-sample validation before promotion.
- 2026-05-17: Phase 2 / strategy optimization research: added `validate_micro_to_macro_lead.py` to directly test the user's lead-lag hypothesis that lower-period anomalies appear before higher-period moves. The validator matches 5m stabilization/weakening events against later 60m breakout/downbreak events using local cache only. Current 5m->60m run on 63 symbols found upside lead coverage of 17.05% with 1.17 average lead hours, while downside lead coverage was only 5.29% with 0.61 average lead hours. This supports the research direction on the upside but is not yet a strong enough standalone trading rule.
- 2026-05-17: Phase 2 / strategy optimization research: added `compare_micro_to_macro_leads.py` to rank lead-lag scenarios across `5m->60m`, `15m->60m`, `5m->day`, and `15m->day`. Current local-cache comparison ranks `15m->60m` best with 30.92% upside lead coverage and 1.85 average lead hours, followed by `5m->60m` at 17.05% and 1.17 hours. Direct day-level prediction is currently weak: `15m->day` upside coverage 2.21%, `5m->day` 0.09%. This suggests the next executable research should use 15m early warning to improve 60m entries rather than jump directly to day signals.
- 2026-05-17: Phase 2 / strategy optimization research: added a research-only 15m lead-context entry filter to `strategy_validator` and `tune_60m_15m_lead_filter.py` to test whether 15m early-warning events improve the leading 60m fit-runner candidate. The hard-filter validation did not qualify: best average return was 13.00% with 100.00% win rate, but only 1.6667 average closed trades and 5.21 average holding days, so it fails sample and holding guardrails. The result suggests 15m early warning is useful as a scoring/ranking signal, not a hard gate.
- 2026-05-19: Phase 2 / strategy optimization research: changed `rank_60m_main_wave_pool.py` so 15m early-warning becomes a score/ranking boost instead of a hard gate. The pool still requires the original 60m setup conditions, but adds `lead_15m_score`, `lead_15m_ok`, and the reason `15分钟提前异动` when a recent 15m MA-reclaim/MACD-recovery event appears before the 60m setup. Refreshing the current local pool produced 12 candidates led by `688256.SH` with score 229.3525 and 15m lead score 61.8722. This remains research-only and does not change strategy defaults or execution.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_15m_weighted_pool.py` to validate the leading 60m fit-runner strategy on the new 15m-weighted 60m main-wave pool across Top3/6/9/12 widths. The validation did not beat the old narrow fit-pool: best width was Top6 with only 1.00% average return, 40.00% win rate, 1.1667 average closed trades, 0.96% max drawdown, and 2.77 average holding days. Top3 was -0.37%, Top9 was 0.54%, and Top12 was -0.05%. This means 15m weighted ranking helps candidate observation but does not yet select executable 60m strategy symbols.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_fit_lead_intersection.py` to combine the 60m per-symbol fit classifier with the 15m lead-scored 60m pool. Current local validation found no strict `fit_and_15m_lead` symbols and only one loose `watch_and_15m_lead` symbol (`603986.SH`). The loose intersection produced 1.07% average return, 100.00% win rate, and 1.0 closed trade, failing sample and return guardrails. The intersection concept is directionally clean but currently too sparse to use as a strategy universe.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_fit_runner_oos.py` to test the leading 60m fit-pool runner for overfitting using time-split and symbol-split validation. Full fit reference remained 6.61% average return, 73.61% win rate, and 4.6667 trades. First 70% time slice reached 8.16%, 80.56% win rate, and 2.6667 trades. Last 30% OOS slice reached 10.01% and 100% win rate but only 1.0 trade, and watch-symbol OOS reached 3.45% and 75.00% win rate but only 1.875 trades. `oos_pass` is false because sample guardrails fail, so the runner is promising but not proven.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_fit_compatible_pool.py` to test whether the leading 60m fit-runner can generalize from the narrow fit pool into expanded fit-compatible pools. Current validation shows expansion improves symbol coverage but dilutes payoff: `fit_only` remains best and target-met at 6.61% average return, 73.61% win rate, and 4.6667 average closed trades; `fit_plus_watch` drops to 4.31%, `compatible_quality` to 4.35%, `compatible_balanced` to 4.76%, and none of the expanded pools meet the 60m guardrails. This confirms the current runner should stay narrow and research-only.
- 2026-05-19: Phase 2 / strategy optimization research: corrected `classify_60m_symbol_fit.py` to default to the current `60m_fit_runner_exit_tuning.json` artifact and write `60m_runner_symbol_fit_classification.json`, then pointed compatible-pool validation at that runner-specific classifier. Reclassification found fit symbols `002008.SZ`, `300308.SZ`, and `002025.SZ`; the runner fit pool validated at 9.20% average return, 84.72% win rate, 4.3333 average closed trades, 1.09% max drawdown, and 4.6858 average holding days. The runner-compatible quality/balanced pool with 5 symbols also met target at 6.69% average return, but broad/watch expansion still failed at 4.75%, so promotion remains blocked by OOS/generalization checks.
- 2026-05-19: Phase 2 / strategy optimization research: updated `validate_60m_fit_runner_oos.py` so OOS validation reads `fit_symbols` from the current runner classifier (`60m_runner_symbol_fit_classification.json`) instead of stale symbols embedded in the runner artifact. The corrected OOS run on `002008.SZ`, `300308.SZ`, and `002025.SZ` kept full-history performance strong at 9.20% average return and 84.72% win rate, but failed OOS guardrails: first 70% time slice had only 1.6667 trades, last 30% OOS returned 4.87% with 1.6667 trades, and watch-symbol OOS returned 2.84% with 2.0 trades. `oos_pass` remains false, so no promotion.
- 2026-05-19: Phase 2 / strategy optimization research: added `filter_60m_runner_robust_symbols.py` to apply a per-symbol robustness filter to the current 60m runner. The filter tests each fit/watch symbol on full history and the last 30% OOS slice, requiring full-history return/trades/holding quality plus positive OOS return, OOS win rate, OOS trades, and OOS holding control. Current local run evaluated 10 candidates and found only `002008.SZ` robust (`full_return` 10.30%, `oos_return` 10.01%, `oos_trades` 3.0, OOS win rate 100%), while `promotion_ready` remains false because at least 3 robust symbols are required. This confirms single-symbol strength but not a generalizable 60m strategy pool.
- 2026-05-19: Phase 2 / strategy optimization research: added `rank_60m_runner_similar_symbols.py` to extract entry features from the robust 60m runner symbol `002008.SZ` and rank research-universe symbols by MA/volume/MACD/compression/near-high similarity. The prototype showed strong 60m launch traits: volume ratio 1.8083, MA7/MA13 +2.7856%, MA13/MA34 +4.7928%, MACD hist/close 1.742%, and close position 87.70%. Similarity ranking found top symbols `002008.SZ`, `002025.SZ`, `002466.SZ`, `600893.SH`, `002050.SZ`, `601138.SH`, `300395.SZ`, and `300308.SZ`, but validation did not meet 60m guardrails: Top3 reached 5.92% average return and 51.39% win rate, while wider pools degraded. Shape similarity alone is insufficient for promotion.
- 2026-05-19: Phase 2 / strategy optimization research: upgraded `rank_60m_runner_similar_symbols.py` from pure shape similarity to combined ranking with full-history and last-30% OOS feedback. Each symbol now records `similarity_score`, `feedback_score`, `combined_score`, full metrics, and OOS metrics, then validates Top3/5/8/12 pools. Current local run improved materially: Top5 (`002008.SZ`, `600150.SH`, `300308.SZ`, `002025.SZ`, `300474.SZ`) met 60m guardrails with 7.24% average return, 80.83% win rate, 3.2 average closed trades, 1.01% max drawdown, and 4.8969 average holding days. Top3 had 8.99% return and 95.83% win rate but failed holding guardrail at 6.2205 days; Top8/12 failed. This is still research-only and needs separate Top5 OOS combination validation.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_feedback_top_oos.py` to time-split validate the feedback-ranked 60m Top5 pool (`002008.SZ`, `600150.SH`, `300308.SZ`, `002025.SZ`, `300474.SZ`). Full-history validation still met guardrails at 7.24% average return, 80.83% win rate, and 3.2 average closed trades, but time-split OOS failed: first 70% had 7.47% return but only 1.2 trades, and last 30% OOS had 5.04% return, 87.50% win rate, 1.4 trades, and 5.4566 holding days. `oos_pass` is false and `promotion_ready` is false because the Top5 was selected with OOS feedback and still lacks enough OOS sample.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_walk_forward_pool.py` to validate 60m runner pool selection with train-before-test walk-forward logic. The selector builds the prototype and ranks symbols only on the first 70% of history, then validates Top3/5/8/12 on the last 30%. Current best Top3 forward result reached 10.01% average return and 100.00% win rate, but only 1.0 average closed trade, so `promotion_ready` remains false. This confirms the current 60m issue is forward sample count, not payoff, and no strategy was promoted.
- 2026-05-19: Phase 2 / strategy optimization research: extended `validate_60m_walk_forward_pool.py` with rolling train/test windows. The script now validates four train-before-test windows (`0.0:0.5:0.5:0.7`, `0.1:0.6:0.6:0.8`, `0.2:0.7:0.7:0.9`, `0.3:0.8:0.8:1.0`) and summarizes pass count, average forward return, and average closed trades. Current rolling result failed promotion with 0/4 passing windows, 3.53% average forward return, and only 0.3333 average closed trades. The 60m runner remains research-only.
- 2026-05-19: Phase 2 / strategy optimization research: added `validate_60m_micro_trigger.py` to directly test the user's micro-to-macro idea as a research-only event strategy. The validator uses 5m/15m reclaim plus MACD recovery as lower-period triggers, requires the next 60m trend/MACD confirmation within 16 hours, then simulates managed exits. Current local results increased sample count but not edge: 5m triggers produced 141 trades, 0.37% average return, 37.59% win rate, and 2.35 average closed trades per symbol; 15m triggers produced 395 trades, 0.48% average return, 43.80% win rate, and 6.5833 average closed trades per symbol. No strategy was promoted.
- 2026-05-19: Phase 2 / strategy optimization research: added tunable confirmation parameters to `validate_60m_micro_trigger.py` and added `tune_60m_micro_confirmation.py` for bounded 15m-trigger -> 60m-confirmation sweeps. A short 30-trial local scan improved the best 15m micro-trigger result from 0.48% to 0.70% average return, with 45.15% win rate, 4.9833 average closed trades per symbol, 1.6388 average holding days, and 1.6163 profit factor, but still no target-met candidates. No strategy was promoted.
- 2026-06-05: Phase 1 / repo foundation: added Git transfer instructions for creating a full-history bundle, cloning it on another computer, and attaching a remote for normal push/pull migration.
- 2026-07-17: Phase 3 / dashboard research: added a cache-first sector tracker package, explicit Eastmoney industry/concept catalog refresh, original 5m board K-line caching, and configurable dual-MA breakout scanning for MA77/MA99 research alerts.
- 2026-07-17: Phase 3 / dashboard pages: added the standalone `/sector-tracker` terminal page with configurable MA windows, industry/concept filters, explicit cache refresh, breakout-first sector ranking, selected-board 5m chart, and recent breakout history.
- 2026-07-17: Phase 3 / sector research: added Guolian local industry/concept constituent parsing, Tencent quote/name enrichment, selected-sector member 5m caching, and research-only prestart detection requiring two recent stock MA breakouts with volume and relative-strength confirmation before the board breaks out.
- 2026-07-17: Phase 3 / sector tracker UI: made sector clicks actively load Guolian constituents and Tencent member bars, added prestart-first board ranking, leading-stock alerts, and a complete selected-sector constituent table linked to each stock's 5m chart.
- 2026-07-17: Phase 3 / sector leader attribution: expanded selected-sector board/member caches to 600 original 5m bars, mapped Eastmoney `影视动漫制作` to Guolian `数字媒体`, added Sina original 5m fallback when Tencent history is shorter, and added member-equal-weight board fallback when Eastmoney board history is blocked. Historical attribution now uses a 480-bar (10 trading day) pre-breakout window with lead-bar count and excess return since the board breakout.
- 2026-07-17: Phase 1 / market data ingestion: added a Tencent batch live snapshot for the actively selected sector, five-second selected-sector quote/chart/member updates, and a 30-second cache-first page refresh for the sector list. Live snapshots pause while the page is hidden and remain research-only.
- 2026-07-17: Phase 3 / sector tracker: switched the tracker from original 5m bars to original 15m bars while keeping MA77/MA99, 600-bar selected caches, 30-second list refresh, and five-second selected-sector quote updates. Ten-trading-day historical leader attribution now uses 160 15m bars.
- 2026-07-17: Phase 3 / sector tracker scope: replaced the Eastmoney industry/concept universe with all 28 current Guolian self-selected stock groups read directly from the local cloud-store index. Each selected group now loads its full Guolian membership and builds an explicitly labeled member-equal-weight 15m series for MA77/MA99 research tracking.
- 2026-07-17: Phase 3 / local panel reliability: fixed the persistent trading-panel launcher to use the repository virtual-environment Python and include the repository root in `PYTHONPATH`, preventing the local API and `/sector-tracker` page from disappearing when an interactive task ends.
- 2026-07-18: Phase 3 / sector-to-stock drill-down: connected sector-tracker member 15m caches to the trading-page `/data/bars` fallback, so clicking a leading or constituent stock opens its existing 600-bar MA77/MA99 chart instead of an empty chart; stock names now travel with the drill-down link.
- 2026-07-18: Phase 3 / MA alert semantics: separated dual-MA events into upward `向上突破` and downward `跌破` for both Guolian watchlist boards and constituent stocks. Alerts, tables, and chart markers now include the event time and close price; downtrends no longer display historical upward leaders as current breakout signals.
- 2026-07-18: Phase 3 / sector tracker visibility: kept every selected Guolian watchlist constituent visible in the right panel when no stock creates a fresh upward-breakout or breakdown event, while preserving event-first and historical-leader views when signals exist.
- 2026-07-18: Phase 3 / multi-period sector tracking: extended Guolian watchlist boards and constituents to independently cached 5m, 15m, 30m, 60m, and day views, added a period selector and period-aware stock drill-down, and retained a ten-trading-day historical-leader window for every period.
- 2026-07-18: Phase 3 / multi-period real-time alerts: added one deduplicated five-second Tencent quote pass across all 28 Guolian watchlist groups and 205 unique stocks, symmetric upward/downward board-context confirmation (same trend, within ±1.5% of MA, at least 60% same-direction breadth), local alert dedup/history, and user-enabled sound/desktop notifications. Optimized all-watchlist cache refresh to download shared members once per period; initial 5m/30m/60m/day warm completed 28/28 groups with zero member failures.
- 2026-07-18: Phase 3 / crossing history drill-down: board rows, board charts, and constituent rows now show the latest upward breakout and latest breakdown independently. Stock charts add a prominent 5m/15m/30m/60m/day switch, recompute and mark both latest MA-cross points for the active level, and merge newer sector-tracker member bars ahead of stale general cache data (verified daily cache through 2026-07-17).
- 2026-07-18: Phase 3 / crossing display reliability: fixed the 30m stock page by migrating the local database before API startup and deduplicating equal K-line timestamps before chart rendering. Upward-breakout and downward-breakdown events now use separate visible cards, compact chart labels, full crosshair-hover OHLC/MA details, and non-clipped direction/time/price rows in the sector list; sector drill-down suppresses unrelated strategy markers.
- 2026-07-18: Phase 3 / trend-qualified crosses and source consistency: upward MA77/MA99 events now require an up bar, positive 20-bar price direction, both averages rising, and MA77 at/above MA99; downward events use the exact mirror. Marker hover tolerance expanded to eight surrounding bars. Stock minute history now keeps Tencent original bars whenever at least 100 rows are available, no longer merges provider caches, labels its actual source, and refreshed all 28 active watchlists/205 stocks for 5m with zero failures.
- 2026-07-18: Phase 3 / latest-cross and crosshair clarity: restored the latest raw dual-MA crossing in each direction even when the broader trend is not confirmed, labeled counter-trend events as `穿越·未确认`, and kept confirmed events as `突破`/`跌破`. Event cards now show exact date, minute, and price; chart crosshair readout/data window are enabled by default with date, OHLC, change, volume, amount, and MA values.
- 2026-07-18: Phase 3 / independent MA crossings: separated every configured average into its own latest upward/downward crossing event and chart marker, so MA77 and MA99 no longer share a misleading combined `breakout` point. Stock charts now show one clear row per MA plus the current dual-line state and trend-confirmed dual-state transitions. Five-second alerts identify the exact crossed MA; board/member dual transitions use `进入双线上/下` or `双线确认` terminology.
- 2026-07-18: Phase 3 / MA marker decluttering: removed inline text from MA crossing arrows on stock and board charts so nearby MA77/MA99 events no longer overlap. The latest event card is pinned by default and remains visible after the cursor leaves; moving within eight bars of another arrow switches the pinned card. Arrow/card colors match their MA line, while the card retains exact direction, date, OHLC, price, and MA values.
- 2026-07-19: Phase 3 / quasi-real-time MA warnings: added board and stock warnings when price is within ±1.5% of MA77/MA99 and actively converging toward the line, with crossing priority and per-K-line deduplication. Alert cards now separate board/stock and near/cross states, show exact time, price, MA value, distance, trend breadth, link to the correct chart, and label Tencent five-second polling, market-closed state, and non-exchange-push status.
- 2026-07-19: Phase 3 / pre-cross trend classification: changed MA breakout confirmation to use the preceding 20-bar price trend excluding the crossing candle. Latest confirmed breakout/breakdown is now retained separately from raw counter-trend crossings; stock/sector charts and five-second alerts label raw events as `反抽未确认` or `回踩未确认`. Verified on 雅克科技 15m: MA77 confirmed breakout 2026-07-09 09:45, MA99 confirmed breakout 2026-07-09 13:15, while 2026-07-13 10:15 is an unconfirmed rebound crossing.
- 2026-07-19: Phase 3 / MA hover attribution: removed the default pinned event card and clear hover details immediately when the cursor leaves the chart or moves beyond eight K-line bars from the nearest arrow. The card now identifies itself as the nearby arrow instead of claiming a persistent lock.
- 2026-07-19: Phase 3 / post-cross confirmation: counter-trend MA crossings now upgrade from `反抽未确认`/`回踩未确认` only after the next completed K-line closes beyond the relevant MA or both configured averages; unfinished real-time bars are excluded. Failed rebounds require a return through the line with the opposite price trend, chart labels expose the resulting state, and the confirming close emits one deduplicated alert. 雅克科技 15m on 2026-07-13 10:15 now classifies both MA77 and MA99 upward crossings as `反抽确认`.
- 2026-07-19: Phase 3 / latest-only MA display: reduced stock and board MA charts to one latest upward signal and one latest downward signal per period. Same-bar MA77/MA99 events merge into one marker, the summary strip shows only those two events, and explicit MA tracking views hide unrelated historical strategy markers.
- 2026-07-19: Phase 3 / two-event MA display: expanded the latest-only view to the two most recent upward and two most recent downward MA events per period. Same-bar MA77/MA99 crossings still merge, so charts render at most four MA arrows while older history remains hidden.
- 2026-07-19: Phase 3 / tracker scope: added a fixed `银行` tracking board (`GLBANK`) alongside the Guolian self-selected boards by merging the local Guolian industry groups `农商行`, `城商行`, `股份制银行`, and `国有大型银行`. The board currently contains 42 deduplicated constituents and keeps the same multi-period cache, MA tracking, and alert behavior as the existing `物理AI` board.
- 2026-07-19: Phase 3 / automatic paper trading: added an opt-in server-side five-second runner for completed 5m MA77/MA99 member signals. It buys the first confirmed stock per board/bar only when board trend, near-MA state, and at least 60% same-direction breadth agree; confirmed downside signals sell existing paper positions symmetrically. Signal hashing prevents duplicate orders, all orders retain paper risk checks and audit logs, and the trading page now shows runtime state, latest execution, enable/disable control, and optional sound/desktop trade alerts.
- 2026-07-19: Phase 3 / persistent mobile alerts: connected automatic paper-trade fills, rejects, and distinct runtime errors to ServerChan personal-WeChat notifications. The SendKey is stored in macOS Keychain and loaded only by the persistent API launcher; it is absent from Git, logs, API status, and generated configuration. Notification delivery results are audited, skipped signals do not notify, and a backend test endpoint verifies the full ServerChan delivery path without requiring the trading page to remain open.
- 2026-07-19: Phase 3 / unified sector workspace: redesigned `/sector-tracker` as the primary operating page with a compact watchlist rail, in-page board/stock K-line switching, persistent multi-period selection, a complete constituent status rail, readable latest upward/downward event cards, and a reduced paper-trading strip containing only automation state, WeChat/desktop alert state, manual stop, account totals, positions, and recent fills. The separate research-heavy trading page remains available but constituent and alert links no longer require it.
- 2026-07-20: Phase 3 / period-aware sector synchronization: limited 5m/15m/30m/60m/day synchronization and chart history to 600/480/360/300/250 bars while preserving a 100-bar buffer beyond a custom long MA. The active synchronization limit is visible beside the refresh control, and desktop K-line height now scales to 70vh with a 680px minimum.
- 2026-07-20: Phase 3 / enlarged recent chart view: changed every sector and constituent period tab to open on an enlarged recent-K-line window (96/80/72/64/80 desktop bars for 5m/15m/30m/60m/day and at most 48 on mobile) while keeping all synchronized history available through drag and explicit range controls.
- 2026-07-20: Phase 3 / custom sector tracking: connected the sector search box to the Eastmoney industry/concept catalog, added one-click import of remote boards and constituents into a local custom catalog, kept Tencent five-second quotes and existing multi-period synchronization for imported boards, and added reversible removal/re-add controls without modifying Guolian self-selected files. Verified the full `创新药` add/remove/re-add flow with 188 constituents and 600 original 5m board bars.
- 2026-07-20: Phase 3 / chart viewport stability: preserved the user's current logical/time viewport when five-second quotes or thirty-second cache refreshes rebuild a sector or constituent chart. Historical pan/zoom now stays fixed during live updates; switching symbol/period or explicitly selecting a range remains the only action that repositions the chart. Replaced the low-sensitivity native wheel zoom with a stronger 32% zoom-in / 45% zoom-out step and added explicit `+`/`−` controls.
- 2026-07-20: Phase 3 / broad paper validation: raised automatic paper capital to 10,000,000 CNY, sized each new stock near 100,000 CNY, capped active holdings at 100 globally and three per board, retained every unique qualified signal, replaced the fixed board proximity rule with a 1.5%-3.5% ATR14-adaptive threshold and 55% breadth, ranked boards and constituents by visible strength scores, and added closed-trade win-rate/realized-PnL reporting.
- 2026-07-20: Phase 3 / silent refresh and complete custom caches: moved the thirty-second server refresh into a visibility-gated React transition, kept five-second quotes local to the live provider, expanded imported-board synchronization from the top 60 to all 200 supported constituents, and added Tencent/Sina Beijing Exchange symbol handling so the `创新药` board can cache all 188 members instead of leaving most rows pending.
- 2026-07-20: Phase 3 / mobile sector readability: declared the device-width viewport so narrow screens use the stacked sector workspace, kept wide constituent tables swipeable, and replaced unsigned nearest-MA values with explicit `高于MA +x%` / `低于MA -x%` labels while keeping the absolute proximity threshold separate.
- 2026-07-20: Phase 3 / board rail navigation: widened compact board rows and added direct press-and-drag horizontal scrolling across the full rail, while preserving vertical scrolling and suppressing accidental link activation after a drag.
- 2026-07-20: Phase 3 / paper trade identification and holdings detail: rounded automatic buys down to A-share 100-share lots without exceeding the 100,000 CNY per-stock target, resolved tracked stock names for positions and fills, expanded holdings to cost/current value/PnL details, and assigned distinct joyful buy, subdued sell, and excited warning sound effects.
- 2026-07-20: Phase 3 / A-share T+1 settlement: calculated Paper sellable quantity from completed fills by Shanghai trade date, exposed same-day buys as zero available shares, blocked same-day exits with an explicit T+1 status, and stopped creating sell events for stocks with no current Paper position.
- 2026-07-20: Phase 3 / manual alert controls: unified automatic-trade and sector-MA browser alerts behind one desktop sound switch, immediately closes active audio when stopped, and added a server-side dashboard switch for ServerChan personal-WeChat reminders without changing automatic Paper trading.
## 2026-07-20 Paper trade lifecycle details and chart links

- Position and automatic-fill payloads now expose Shanghai buy/sell times, human-readable MA reasons, and board context.
- The sector workspace shows buy/sell timestamps and reasons; clicking a stock opens its K-line in the related board while preserving the active period and MA settings.
## 2026-07-20 Restore board context as a Paper trade gate

- Automatic 5m Paper entries and exits now require the board to move in the same direction and either be near the crossed MA or already be on the matching side of it.
- Board breadth remains visible context and is not a hard execution threshold.
## 2026-07-20 Split Paper entry and exit periods

- Automatic Paper buys use qualified 5m MA77/MA99 upward crosses.
- T+1 is settlement eligibility only; exits wait for a new qualified 15m MA77/MA99 downward cross and never sell merely because the next trade date arrived.
- The live runner reuses one quote batch while evaluating 5m entry and 15m exit alerts.
## 2026-07-20 Correct Paper exit period to 5m

- T+1 remains settlement eligibility only, while both automatic entries and exits use qualified 5m MA77/MA99 crosses.
- Without a 5m breakdown the position remains held; 15m upward MA progress is observation context and does not execute an order.

## 2026-07-20 Tencent native weekly bars

- Added native Tencent week-K retrieval, period-aware cache warming, and weekly member history in the sector tracker.
- Added the weekly chart tab with a 250-bar synchronization budget; board weekly bars use native board history when available and constituent equal-weight synthesis otherwise.
- Warmed all 32 tracked boards to 250 weekly bars. Imported-board constituent-list failures now reuse the existing local membership cache while stock weekly bars remain sourced from Tencent.

## 2026-07-20 Weekly pullback plus 15-minute entry

- Added a second automatic Paper entry: the latest four completed weekly board candles must remain above MA77/MA99 while their distance to the nearest line generally contracts, and the current weekly candle must touch the adaptive MA zone without materially failing below both lines.
- A weekly setup only enters the visible watch list. Buying requires both the board and a constituent to complete an upward 15-minute MA77/MA99 cross and then retain the line on the next completed 15-minute candle; qualifying constituent confirmation must be within one hour of board confirmation.
- Reused one Tencent quote batch across 5m/15m/week snapshots, retained the original 5m entry/exit path and T+1 rules, and recorded the new entries under `paper_auto_weekly_15m` for separate validation.

## 2026-07-21 Leader-first 15-minute entry

- Removed the lagging requirement that the 15-minute board itself must cross and confirm MA77/MA99 before a leader can be bought.
- After the weekly pullback setup, the board only needs to remain below a 15-minute MA77/MA99, enter its adaptive near zone, and actively close the distance. A constituent becomes eligible as soon as its own 15-minute upward cross is retained by the next completed candle.
- Candidates remain ordered by signal time and strength; a board that is far from the averages or moving away from them cannot authorize this entry.

## 2026-07-21 Higher-timeframe continuation entry

- Replaced the legacy broad 5-minute buy with a continuation setup: a completed 30-minute or 60-minute candle must place both the board and constituent above MA77 and MA99.
- The constituent must then complete a 5-minute upward MA77/MA99 recross and retain the crossed line on the following completed 5-minute candle. Entries farther than the board's 1.5%-3.5% adaptive threshold are rejected as chasing.
- Kept 5-minute breakdown exits and T+1 unchanged, stored continuation orders under `paper_auto_continuation_5m`, and verified that no unclassified raw 5-minute breakout can reach automatic execution.

## 2026-07-21 Per-board Paper capacity

- Increased the automatic Paper holding cap from three to six active stocks per board while retaining the 100-position global cap and approximately 100,000 CNY sizing per stock.
# 2026-07-21: Sector行情后台渐进同步

- `/sector-tracker/refresh` 改为立即返回后台任务 ID，新增进度查询接口。
- 成员/板块完成后逐个原子写入 JSON 缓存，前端按进度渐进刷新。
- 前端周线实时代理和板块打开代理允许 `week`，不再返回 400。

## 2026-07-21 板块搜索离线回退

- 板块搜索始终优先读取本地完整目录，不等待东方财富联网；目录过期、断网或刷新返回空数据时仍立即返回已有缓存。
- 成分股下载改用已验证可用的东方财富 `push2delay` 节点，避免板块已加入但成分股和 K 线无法缓存。
- 页面的行情同步改为一个后台任务依次补齐 5m/15m/30m/60m/日线/周线，各周期使用独立的历史根数上限并汇总显示进度。
- 均线预警区改为自动买卖条件预警：买入仅保留周线回踩+15m启动和高周期延续+5m确认，卖出仅保留当前持仓股的5m向下接近/跌破；板块自身异动、未持仓卖出和旧的普通穿越不再显示或提醒。

## 2026-07-21 强势延续买点统一龙头排序

- 第二类买点改为个股已完成15/30分钟同时在MA77/99上方，5分钟回踩再突破并由下一根完成K线确认。
- 同板块候选按龙头分排序：15分钟领先25分、超额涨幅30分、突破量能20分、回踩质量15分、当日相对强度10分。
- 60分钟只作参考；龙头分和排名写入交易事件、订单理由、桌面及微信提醒。

## 2026-07-21 自动买入排除ST

- 周线回调和强势延续两类买入都排除ST、*ST和S*ST股票，并在执行入口再次校验。
- ST限制不影响已持仓股票按T+1和5分钟跌破规则卖出。

## 2026-07-21 自动买卖条件自然语音预警

- 为周线回踩+15分钟启动、高周期延续+5分钟确认两套策略增加只读的接近买点预警，不进入订单执行路径。
- 自动买卖条件区域新增标准普通话自然语音：接近买卖点播报板块、龙头/持仓股和策略距离，Paper 成交播报板块、股票、方向、价格和时间。
- 语音通过本地 MLX-Audio/Kokoro 生成，沿用统一桌面提醒开关、顺序播放和去重逻辑。

## 2026-07-21 强势延续增加板块多数下跌否决

- 分别统计板块成分股15分钟和30分钟低于MA77/99双线的比例，任一周期达到50%即停止该板块第二类买入。
- 两个周期均有有效数据且低于50%时，才继续检查个股5分钟确认与龙头分。

## 2026-07-21 强势延续增加回踩与早盘高走买点

- 5分钟买点扩展为重新上穿确认、双线上方回踩再启动、早盘放量突破首根5分钟K线高点三类。
- 三类统一要求15/30分钟双线上方、板块多数下跌否决、龙头分至少45、当日强度板块前20%。
- 买点类型、强度排名写入订单、交易事件和微信提醒。
# 2026-07-21: Tencent shared quote cache

- Added one server-side Tencent quote poller shared by the sector workspace and automatic Paper runner.
- Active boards and held stocks refresh on a 3-second cycle; the remaining universe rotates on a 10-second cycle without duplicate focus requests.
- Added 5/10/20/30-second failure backoff, lower off-market frequency, cache status metadata, and non-overlapping 3-second browser reads.

## 2026-07-21 Paper 双均线收盘卖出

- 自动卖出只接受已完成 5 分钟 K 线收盘同时跌破 MA77 和 MA99 的新信号。
- 未完成 K 线、只跌破单条均线和板块方向不再触发卖出；持仓与 T+1 校验保持不变。

## 2026-07-21 Paper 双均线状态卖出

- 自动卖出从“仅首次跌破事件”改为“最新完成 5 分钟收盘仍低于 MA77 和 MA99”。
- 首次跌破发生在 T+1 不可卖期间时，下一交易日只要完成 K 线仍低于双线即可卖出。

## 2026-07-21 Paper 5m/15m 双周期卖出确认

- 自动卖出要求最新完成 5 分钟和 15 分钟 K 线都收盘低于 MA77、MA99。
- 任一周期未跌破双线都不卖；双周期满足后继续执行持仓和 T+1 校验。
- 行情缓存暂时缺少实时报价时，结束时间仍在未来的分钟 K 线不再被误判为已完成。

## 2026-07-21 自动交易完整复盘流水

- 自动交易成交按 FIFO 配对为开仓、平仓复盘记录，保留全部历史，不再只展示最近 10 笔。
- 每笔平仓显示买卖价格、买卖时间、持有时长、买卖理由、已实现盈亏和收益率；未平仓剩余数量独立保留。
- 自动交易胜率和已实现盈亏统一从同一份配对流水计算。

## 2026-07-21 Paper 跨日卖出状态继承

- 5m/15m 完成 K 线持续低于 MA77、MA99 时，每个交易日重新获得一次卖出资格，不再被旧信号日期过滤。
- 同时要求两个周期实时状态仍低于双线，成交使用实时价；同日按评估日期去重，T+1 保持不变。

## 2026-07-21 自动交易复盘文字对比度

- 白色板块工作区的弱化文字改为深灰，避免浅色文字不可读。
- 表头、股票代码和辅助统计文字统一加深，买卖与盈亏继续按红绿显示。

## 2026-07-21 自动交易记录按成交时间展示

- 左侧继续显示当前持仓，右侧恢复为买入/卖出逐笔成交流水。
- 成交记录按时间倒序，最新交易置顶；卖出行保留 FIFO 已实现盈亏和收益率。

## 2026-07-23 板块页面扫描缓存

- 板块扫描结果持久化到本地，相同周期和均线参数只计算一次，服务重启后也可立即读取。
- 行情同步完成后立即清除缓存，避免展示旧扫描结果；首次无缓存时页面等待上限提高到 15 秒，不再误显示 0 个板块。
- 板块页面主同步按钮改为只同步当前周期；全周期同步移入次级菜单，避免日常操作触发六个周期的长任务。

## 2026-07-21 雅克科技情绪量化试点

- 仅为雅克科技增加恐慌/亢奋分、黄金分割支撑与反弹压力、5m/15m状态和买卖观察提示。
- 页面每5秒读取共享行情缓存；试点只做研究预警，不进入自动交易。
- 修复现价接近黄金分割压力位时卖出观察接口返回字段缺失的问题。

## 2026-07-21 情绪量化分析推广到全部个股

- 板块工作区打开任意A股时都显示恐慌/亢奋、黄金分割支撑压力和5m/15m状态。
- 只计算当前选中个股并每5秒读取共享行情缓存，不批量扫描全市场，不影响自动交易性能。
- 支持窗口首日即为高点的长期下跌走势；周期缓存不足时提示先同步全部周期。

## 2026-07-21 修复13:00后板块行情卡住

- 前台3秒实时接口只计算当前板块，不再重复扫描36个板块和全市场成分股。
- 自动Paper交易继续使用独立的全市场多周期扫描，不改变买卖规则。
- 增加13:00首根5分钟分桶和午休边界回归测试。

## 2026-07-22 重新上穿按交易时段确认

- 早盘10:30前重新上穿后等待两根完成5分钟K线，普通时段等待一根。
- 14:30至14:50允许完成上穿K线直接确认，14:50后停止5分钟延续策略新开仓。
- 所有时段单只仍按10万元下单，其他买卖条件不变。

## 2026-07-29 全周期自动刷新调度

- 新增交易时段后台调度器，按固定间隔自动调用 `/sector-tracker/refresh` 的全周期模式。
- 复用现有板块刷新逻辑并加互斥锁，避免手动刷新和自动刷新同时跑。
- 保留当前周期手动同步按钮和全周期手动维护入口，不改页面交互。
