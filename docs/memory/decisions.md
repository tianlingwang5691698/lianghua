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

## D005: QMT adapter starts disabled and non-executable

Status: accepted
Date: 2026-04-27

Decision:
QMT adapter must begin as a disabled stub. It may expose broker interface methods, but it must reject orders until real QMT integration and explicit enablement are implemented.

## D006: Live implementation requires explicit approval phrase

Status: accepted
Date: 2026-04-27

Decision:
Do not implement live order execution until the user explicitly says "批准开始实盘实现".

## D007: Real market data providers start disabled

Status: accepted
Date: 2026-04-27

Decision:
Real market data provider adapters such as Tushare must start disabled and must not perform network calls unless explicitly enabled and implemented.

## D008: Database schema changes use migrations

Status: accepted
Date: 2026-04-27

Decision:
Use Alembic migrations for normal database schema setup and changes. `init_db.sh` is development-only.

## D009: Market data provider route

Status: accepted
Date: 2026-04-28

Decision:
Use QMT/xtquant as the future real-time primary source for QMT simulation and live trading, Tushare Pro as the research/backtest data source, AkShare as validation/cache fallback, and JoinQuant as research reference only.

## D010: Eastmoney direct provider for行情 only
Status: accepted
Date: 2026-04-29

Decision:
Eastmoney direct adapter may be used as a market-data-only source for A-share K-lines and cache warming when explicitly enabled. It must not provide trading, account, order, position, or fill functions.

## D011: Hybrid market data orchestration
Status: accepted
Date: 2026-04-29

Decision:
Hybrid market data may combine explicitly enabled quote, historical, minute, and local cache sources for the dashboard. It is market-data-only and must not provide trading, account, order, position, or fill functions.

## D012: Dashboard read paths are cache-first
Status: accepted
Date: 2026-04-29

Decision:
Trading dashboard read endpoints must not block normal page rendering on external market data calls. External providers should be used by explicit refresh/warm actions or explicitly enabled live quote mode; otherwise the dashboard reads cache first and fails fast.

## D013: Default dashboard buy setup strategy
Status: accepted
Date: 2026-04-30

Decision:
The trading dashboard uses `ma_reversion_w_macd` as the default buy-point signal strategy, with MA7/MA13/MA77/MA99 as the primary moving-average set. The strategy is signal-only and must still pass risk checks before paper execution.

## D014: Intraday buy setup uses period-specific sensitivity
Status: accepted
Date: 2026-04-30

Decision:
The `ma_reversion_w_macd` dashboard signal keeps the same W-bottom and MACD contraction structure, but 30m/60m use period-specific deviation sensitivity because original minute history is much shorter than daily history. It remains signal-only and must not create synthetic minute bars.

## D015: Market monitor live quote fallback is config-gated
Status: accepted
Date: 2026-05-01

Decision:
Market monitor may fill missing latest prices from a quote-only provider when `MARKET_DATA_LIVE_QUOTE_ENABLED=true`. Historical K-line data remains cache-first and must not be synthesized from live quotes.

## D016: Default dashboard strategy emits buy and sell signals
Status: accepted
Date: 2026-05-01

Decision:
The `ma_reversion_w_macd` strategy emits W-bottom buy signals and mirrored M-top sell signals. Both remain signal-only and must pass risk checks before Paper Broker execution.

## D017: Tencent fallback provides original K-line data
Status: accepted
Date: 2026-05-01

Decision:
Tencent market data may be used as a quote, daily K-line, and minute K-line fallback when explicitly enabled through live quote/hybrid settings. It remains market-data-only and must not synthesize minute bars from daily bars.

## D018: Minute K-line reads request full provider-available history
Status: accepted
Date: 2026-05-01

Decision:
Minute K-line reads should request the API limit window up to 20000 rows and display all original rows returned by the provider. If a provider only returns a shorter original window, the system must not fill the gap with derived minute bars.

## D019: Minute K-line cache accumulates locally
Status: accepted
Date: 2026-05-01

Decision:
Minute K-line cache warming must merge provider-returned original minute rows into local cache by trade time. Repeated daily runs should accumulate available original minute history without synthesizing missing bars.

## D020: Buy setup strategy emits paired exits
Status: accepted
Date: 2026-05-01

Decision:
The `ma_reversion_w_macd` strategy should emit a paired sell exit after a W-bottom buy once rebound momentum recovers and then fades. This keeps minute-level buy setups from remaining unpaired while still avoiding synthetic signals or direct broker execution.

## D021: Strategy quality must be measured by paired trades
Status: accepted
Date: 2026-05-02

Decision:
Strategy correctness must be evaluated from closed buy/sell trade pairs, not from visual marker counts. The dashboard should expose win rate, average return, profit factor, drawdown, and open trade count for the current symbol and period.

## D022: Dashboard compares strategy quality across periods
Status: accepted
Date: 2026-05-02

Decision:
The trading dashboard should compare the active strategy across all supported K-line periods for the same symbol, showing signal counts and paired-trade performance so period selection is based on measured results, not marker density alone.

## D023: Main wave trend is a separate strategy
Status: accepted
Date: 2026-05-02

Decision:
The main-wave approach must be implemented as `main_wave_trend` instead of replacing `ma_reversion_w_macd`. It uses bullish MA7/MA13/MA77/MA99 alignment, rising long MAs, breakout, volume expansion, and MACD strength for entries, then trend-support or MACD weakening exits.

## D024: Main wave parameters are optimized before changing defaults
Status: accepted
Date: 2026-05-02

Decision:
`main_wave_trend` parameter changes must be evaluated through a grid result table before changing default strategy values. Optimization output ranks breakout lookback and volume multiplier combinations by paired-trade performance.

## D025: Main wave recommendations require enough closed trades
Status: accepted
Date: 2026-05-02

Decision:
`main_wave_trend` optimization recommendations must filter out parameter combinations with too few closed trades. The default recommendation threshold is at least 10 closed trades, while raw optimization rows may still be returned for inspection.

## D026: Main wave exits are optimized before changing defaults
Status: accepted
Date: 2026-05-02

Decision:
`main_wave_trend` exit behavior may be tested with exit mode and stop-loss parameters in optimization, but default signal behavior must remain unchanged until a parameter set has enough closed trades and better paired-trade performance.

## D027: Applied strategy parameters remain paper-only
Status: accepted
Date: 2026-05-02

Decision:
Applying recommended `main_wave_trend` parameters only changes dashboard query parameters, paper signal generation, and paper execution requests. It must not enable live trading, bypass risk checks, or persist as a new default strategy until separately approved.

## D028: Main wave scanning is research-only
Status: accepted
Date: 2026-05-02

Decision:
Cross-symbol `main_wave_trend` scanning is a research and dashboard ranking feature only. Scan results may link to Paper-only strategy parameters, but must not trigger orders, change live settings, or promote parameters to defaults automatically.

## D029: AI research scoring is research-only
Status: accepted
Date: 2026-05-02

Decision:
AI/news/announcement/fundamental scoring must remain a research-only ranking layer. It may combine technical performance, sector context, news, announcements, and valuation signals, but it must not trigger orders, bypass risk checks, or enable live trading.

## D030: Research events are local-cache-first
Status: accepted
Date: 2026-05-02

Decision:
News and announcement inputs for AI research scoring must read from a local research-event cache by default. External news/announcement fetchers may be added later, but they must be explicitly enabled and write normalized events into the cache before affecting dashboard scores.

## D031: Main wave is the primary dashboard strategy
Status: accepted
Date: 2026-05-02

Decision:
The trading dashboard should default to `main_wave_trend` as the primary strategy while still overlaying `ma_reversion_w_macd` rebound signals on the same K-line chart for context. Paper execution continues to use the selected active strategy and must remain risk-checked.

## D032: Research module defaults on but remains cache-first
Status: accepted
Date: 2026-05-02

Decision:
News and announcement research should be enabled by default for dashboard scoring. Dashboard reads remain cache-first; external fetch attempts must run through explicit refresh/scheduled jobs, use timeout/fallback, and write normalized events to the local research cache before scores consume them.

## D033: Cninfo is the first real announcement fetcher
Status: accepted
Date: 2026-05-03

Decision:
Cninfo may be used as the first real announcement fetcher for manual research refresh. Fetch failures must degrade to local cached research events, and fetched announcements must be normalized and merged into the local research cache before dashboard scoring reads them.

## D034: Eastmoney news is a supplemental research source
Status: accepted
Date: 2026-05-03

Decision:
Eastmoney may be used as a supplemental stock-news source through the research refresh pipeline. It must not replace Cninfo/official announcement sources, and failures must degrade independently without blocking announcement refresh or dashboard scoring.

## D035: Strategy buy/sell markers use four periods only
Status: accepted
Date: 2026-05-03

Decision:
Dashboard strategy buy/sell markers and signal performance should only be generated for 15m, 30m, 60m, and day K-line periods. Other K-line periods may remain available for visual chart review, but must not show strategy buy/sell points or produce paper-executable signals.

## D036: Research events persist in SQLite
Status: accepted
Date: 2026-05-03

Decision:
News and announcement research events should persist in the `research_events` SQLite/database table. JSON research files are seed/import inputs only; refreshes and scoring should read and write the database table for deduplication, history lookup, and scoring replay.

## D037: Research score trace is explanatory only
Status: accepted
Date: 2026-05-03

Decision:
Research event score traces may explain how news and announcement sentiment/impact affect research scores, but they remain research-only and must not trigger orders, bypass risk checks, or change live/paper execution behavior.

## D038: Heavy research scans do not block dashboard open
Status: accepted
Date: 2026-05-03

Decision:
Cross-symbol strategy/research scans must be explicit user-triggered actions or background jobs. The default trading dashboard load should not wait for expensive scans that can make the panel appear unavailable.

## D039: Main wave default exit avoids small swing sells
Status: accepted
Date: 2026-05-03

Decision:
The default `main_wave_trend` exit should model a daily main-wave hold, not a short swing exit. Default sells require protective loss, confirmed long-support failure after the trade has reached a meaningful wave gain, or trailing protection after a meaningful peak gain. MA13/MACD and MA7-cross exits remain available only as explicit exit modes.

## D040: Main wave default entry requires confirmed breakout quality
Status: accepted
Date: 2026-05-03

Decision:
The default `main_wave_trend` buy signal should avoid weak or marginal breakouts. A default主买 requires bullish MA7/MA13/MA77/MA99 stacking, rising short and long MAs, close at least 1% above the prior breakout high, volume expansion, and MACD histogram strength near the recent peak.

## D041: Main wave buy quality is explanatory signal metadata
Status: accepted
Date: 2026-05-03

Decision:
`main_wave_trend` buy signals may include quality metadata such as `quality_score` and `quality_label` to explain breakout strength. This metadata is signal explanation only and must not bypass risk checks or enable execution by itself.

## D042: Short swing is a separate 1-2 day strategy
Status: accepted
Date: 2026-05-03

Decision:
The 1-2 day short-term operation model must be implemented as `short_swing_1_2d`, separate from `main_wave_trend` and `ma_reversion_w_macd`. It is signal-only, daily by default, uses volume-breakout candidate entries and 1-2 day exits, and must still pass risk checks before Paper Broker execution.

## D043: Main wave stock selection has an independent research scan
Status: accepted
Date: 2026-05-03

Decision:
`main_wave_trend` stock selection should use a dedicated research-only scan that combines main-wave technical performance, sector context, and cached news/announcement scoring. It must remain separate from short-swing selection and must not trigger orders or bypass risk checks.

## D044: Short swing stock selection is a daily research scan
Status: accepted
Date: 2026-05-03

Decision:
`short_swing_1_2d` stock selection should use a dedicated daily research-only scan. It should only surface symbols with a latest daily short-swing buy candidate, rank by signal quality plus cached news/announcement research score, remain separate from main-wave selection, and must not trigger orders or bypass risk checks.

## D045: Daily plan page is research and paper-only
Status: accepted
Date: 2026-05-03

Decision:
The daily review and tomorrow plan page should aggregate research scans, cached news/announcements, risk status, and Paper positions into an operator checklist. It remains research/Paper-only and must not trigger live orders, bypass risk checks, or replace the trading dashboard execution flow.

## D046: Daily plan decisions are persistent but non-executing
Status: accepted
Date: 2026-05-03

Decision:
Daily plan confirm/reject actions should persist to `daily_plan_items` and write audit logs for later review. They are operator annotations only and must not execute orders, change strategy defaults, or bypass Paper Broker and risk checks.

## D047: Daily plan review tracks execution and outcome separately
Status: accepted
Date: 2026-05-03

Decision:
Daily plan review must track operator decision, execution status, and outcome status separately. Execution/outcome review fields are for analytics and accuracy tracking only; they must not execute orders, alter strategy defaults, or bypass risk checks.

## D048: Daily plan auto-review uses next daily close return
Status: accepted
Date: 2026-05-03

Decision:
Daily plan auto-review should calculate outcome from the saved plan date daily close to the next available daily close. Positive return marks hit; non-positive return marks miss; rejected or not-executed items are skipped. Auto-review remains analytics-only and must not execute orders or alter strategies.

## D049: Daily plan history is analytics-only
Status: accepted
Date: 2026-05-03

Decision:
Daily plan history should aggregate saved daily plan items by date for review statistics only. It must not alter plan decisions, execute orders, change strategy defaults, or bypass Paper Broker and risk checks.

## D050: Historical plan details stay read-only
Status: accepted
Date: 2026-05-03

Decision:
Daily plan history detail rows should expose saved symbols, actions, strategies, review status, and returns for audit review only. Expanding history must not change plan records, execute orders, or alter strategy behavior.

## D051: Strategy review aggregates saved plan outcomes only
Status: accepted
Date: 2026-05-04

Decision:
Strategy-level daily plan review should aggregate persisted plan item outcomes by strategy name. It is analytics-only and must not recalculate signals, change strategy defaults, execute orders, or bypass risk checks.

## D052: Fixed local panel services use launchctl on macOS
Status: accepted
Date: 2026-05-04

Decision:
The fixed local trading panel should use launchctl on macOS to keep the API and web services alive after startup commands exit. This only manages local development services and must not enable live trading or bypass Paper Broker and risk checks.

## D053: Daily plan sample history is local analytics data only
Status: accepted
Date: 2026-05-04

Decision:
Seeded daily plan history samples are local demo/review data for the dashboard. They must use `sample_seed` source, must not create orders/fills/positions, and must not affect strategy defaults or live trading.

## D054: Trading dashboard prioritizes fast first paint
Status: accepted
Date: 2026-05-04

Decision:
The trading dashboard should prefer a fast first render with fallback values over waiting for every secondary signal, research, scan, and optimization request. This does not change strategy logic, order execution, or risk checks.

## D055: Main wave v2 is a separate research strategy
Status: accepted
Date: 2026-05-04

Decision:
`main_wave_trend_v2` should exist alongside the original `main_wave_trend` and focus on strong-trend pullback reclaim entries instead of chasing confirmed breakouts. It is signal/research only and must not replace live execution defaults or bypass risk checks.

## D056: Strategy comparison is research-only
Status: accepted
Date: 2026-05-04

Decision:
Strategy comparison should aggregate signal performance for multiple strategies on the same symbol and period for research review only. It must not change strategy defaults, generate orders, or bypass Paper Broker and risk checks.

## D057: Strategy compare cache is short-lived and research-only
Status: accepted
Date: 2026-05-04

Decision:
Strategy comparison can use a short-lived in-process TTL cache to speed repeated research views. Cached comparison results must not drive orders, change strategy defaults, or bypass risk checks.

## D058: Trading panel strategy compare link is navigation-only
Status: accepted
Date: 2026-05-04

Decision:
The trading panel may link to strategy comparison using the current symbol and period. This is a navigation-only research action and must not execute orders, change strategy defaults, or bypass risk checks.

## D059: Strategy compare plan action saves local plan only
Status: accepted
Date: 2026-05-04

Decision:
The strategy comparison page may save the best strategy candidate into `daily_plan_items` as a confirmed local plan item. This is a planning annotation only and must not create orders, fills, positions, or bypass risk checks.

## D060: Main wave v3 is a stricter research variant
Status: accepted
Date: 2026-05-04

Decision:
`main_wave_trend_v3` should exist alongside previous main-wave strategies as a stricter research-only variant focused on reducing early failed entries with tighter support/volume/quality filters and early-failure exits. It must not replace live execution defaults or bypass risk checks.

## D061: Strategy comparison ranks by risk-adjusted score
Status: accepted
Date: 2026-05-04

Decision:
Strategy comparison should choose the displayed best strategy by a risk-adjusted score that penalizes high drawdown and too few closed trades, rather than average return alone. This is research-only and must not execute orders or change strategy defaults.

## D062: Strategy reports use real holding days
Status: accepted
Date: 2026-05-04

Decision:
Signal performance reports should calculate average holding time from buy and sell timestamps as `average_holding_days`. `average_holding_signals` remains backward-compatible but must not be used as the trading hold-time metric.

## D063: Old main-wave entry is retired
Status: accepted
Date: 2026-05-04

Decision:
The original `main_wave_trend` should no longer appear as a selectable dashboard or strategy-comparison option. Existing `main_wave_trend` API/query links may remain as a compatibility alias to `main_wave_trend_v2`, but new UI paths should use V2 or V3 explicitly.

## D064: Main-wave playbook is period-specific
Status: accepted
Date: 2026-05-04

Decision:
Main-wave strategy behavior should be period-specific. Day K remains a swing-style main-wave setup with holding-time score penalties, while 15m/30m/60m use intraday parameters, shorter long-MA windows, shorter preheat windows, and quick failure/profit exits to match ultra-short trading behavior. This remains signal-only and must not bypass risk checks.

## D065: Strategy optimizer uses random stock validation
Status: accepted
Date: 2026-05-04

Decision:
The project-local strategy optimizer should validate candidates against a random sample of locally cached A-share symbols by default, with a fixed seed for reproducibility. The optimizer is research-only: it must not execute orders, change strategy defaults, bypass risk checks, or enable live trading.

## D066: Strategy optimizer scores playbooks, not just strategy names
Status: accepted
Date: 2026-05-04

Decision:
Strategy optimizer ranking should score candidate playbooks such as intraday quick, rebound, and day main-wave with separate holding-time, sample-size, drawdown, win-rate, and return rules. Negative average return must be penalized strongly. This remains research-only and must not execute orders, change defaults, bypass risk checks, or enable live trading.

## D067: Strategy optimizer research score is a small ranking bonus
Status: accepted
Date: 2026-05-04

Decision:
Strategy optimizer candidates may include local sector, core-stock, news, announcement, value, and risk research scores as `research_score` and `research_bonus`. The bonus must stay small relative to technical backtest performance so research context cannot make a negative-return strategy look production-ready. This remains research-only and must not execute orders, change defaults, bypass risk checks, or enable live trading.

## D068: Entry-structure filters belong to strategy optimizer research
Status: accepted
Date: 2026-05-05

Decision:
Strategy optimizer candidates may declare `entry_filters` for historical research, including trend strength, volume ratio, chase-distance, and quality thresholds. These filters are applied only during optimizer validation by filtering candidate buy/sell pairs, must avoid future data, and must not change strategy implementations, dashboard defaults, broker execution, or risk checks.

## D069: Short quick and main-wave are separate strategy families
Status: accepted
Date: 2026-05-05

Decision:
Short-term quick trading should use a separate `short_quick_v1` strategy family for 15m/30m/60m validation, with low drawdown, short holding, and positive expectancy as the primary goal. Main-wave strategies should remain separate for swing/main-wave validation and should not be treated as the default intraday quick strategy. This remains signal/research only and must not execute orders, change live defaults, bypass risk checks, or enable live trading.

## D070: Optimizer must choose strategy candidates per K-line level
Status: accepted
Date: 2026-05-05

Decision:
Strategy optimization must report separate best candidates for 15m, 30m, 60m, and day periods. A global average leaderboard is insufficient for selecting trading playbooks because each period has different holding time, sample size, return, and drawdown constraints. These per-period choices remain research-only and must not execute orders, change live defaults, bypass risk checks, or enable live trading.

## D071: Period-by-period optimization starts with 60m
Status: accepted
Date: 2026-05-05

Decision:
Strategy optimization should proceed one K-line level at a time, starting with 60m because it was closest to positive expectancy. New period-specific candidates may improve sample size and score, but a candidate must remain unqualified when average return is not positive or other playbook constraints fail. This remains research-only and must not execute orders, change live defaults, bypass risk checks, or enable live trading.

## D072: 60m short-quick candidates require MA slope quality search
Status: accepted
Date: 2026-05-05

Decision:
60m short-quick optimization may search MA13/MA34 slope quality filters to reduce weak-trend entries. A candidate is still research-only and must not be promoted to trading defaults, live execution, or broker orders solely because one random validation run turns slightly positive.

## D073: 60m return optimization keeps sample-size guardrails
Status: accepted
Date: 2026-05-05

Decision:
Karpathy-style 60m strategy optimization may search many short_quick_v1 parameter candidates for higher average return, but return leaders must still require enough closed trades to avoid overfitting. The output remains research-only and must not change broker execution, live settings, or dashboard defaults automatically.

## D074: 8pct 60m return target requires proof before promotion
Status: accepted
Date: 2026-05-05

Decision:
60m high-return optimization must explicitly report whether average return >= 8% with enough closed trades is met. If the target is not met on random cached symbols, the candidate must remain research-only and must not be presented as a generally applicable strategy.

## D075: 60m success optimization shifts from 8pct target to validated positive expectancy
Status: accepted
Date: 2026-05-05

Decision:
For 60m ultra-short research, if the 8% average-return target is not generally supported by random cached-symbol validation, optimization should focus on positive expectancy with acceptable win rate, enough trades, controlled drawdown, and short holding time. Candidates below the strict target remain research-only and must not become execution defaults automatically.

## D076: 30m optimization requires its own technical structure
Status: accepted
Date: 2026-05-06

Decision:
30m optimization must not blindly reuse the 60m short_quick_v1 structure when random cached-symbol validation shows weak win rate and insufficient positive return. Continue treating 30m candidates as research-only until a separate 30m structure meets explicit return, win-rate, trade-count, drawdown, and holding-time targets.

## D077: 30m optimizer uses active-trade return plus coverage
Status: accepted
Date: 2026-05-06

Decision:
30m return optimization should score average return on cases with closed trades while also reporting all-case average return and case coverage. No-trade symbols must not dilute per-trade return, but low coverage must remain visible and penalized to avoid overfitting. This remains research-only and must not execute orders, change live defaults, bypass risk checks, or enable live trading.

## D078: Intrabar target-profit validation is research-only
Status: accepted
Date: 2026-05-06

Decision:
For 30m OHLC backtests, optimizer candidates may enable intrabar target-profit validation to model a limit sell when the bar high reaches the target price. This parameter is off by default and must not imply guaranteed real execution, change dashboard defaults, bypass risk checks, or enable live trading.

## D079: 30m high-return validation needs strength-filtered symbol pools
Status: accepted
Date: 2026-05-06

Decision:
30m high-return optimization may pre-filter the random validation pool to locally cached strong symbols using daily momentum, MA20/MA60 position, and volume ratio. This is research-only sampling and must still report the sampled symbols, target status, trade count, win rate, coverage, and return. It must not change dashboard defaults, execute orders, bypass risk checks, or enable live trading.

## D080: 30m target-stop-time exit is research-only
Status: accepted
Date: 2026-05-06

Decision:
`short_quick_v1` may expose a `target_stop_time` exit mode for optimizer research so high-return candidates can avoid early momentum/trailing exits and hold until target, stop, or time exit. The default remains managed exits, and this mode must not be promoted to paper/live defaults until validated separately.

## D081: 30m relative-strength entry filters are research-only
Status: accepted
Date: 2026-05-06

Decision:
30m optimizer candidates may require entry-time relative strength versus same-period `000001.SH` context bars. The filter may only use bars available up to the candidate buy time, must report whether the target is met, and remains research-only. A >5% return candidate with insufficient closed trades must not be promoted to dashboard defaults, paper defaults, live trading, or broker execution.

## D082: Research cache expansion must be explicit
Status: accepted
Date: 2026-05-07

Decision:
Strategy optimizer cache expansion may fetch network K-line data for a curated research universe only through explicit scripts requiring `--allow-network`. The fetched cache can enlarge validation samples, but it must not enable network market data by default, change dashboard defaults, execute orders, bypass risk checks, or promote candidates automatically.

## D083: 30m stable target replaces hard 5pct chasing
Status: accepted
Date: 2026-05-07

Decision:
30m ultra-short optimization should use a stable target profile before chasing 5%+ returns: target active average return >= 2%, average closed trades >= 4, win rate >= 58%, and visible coverage. A candidate meeting this target remains research-only and must not change dashboard defaults, paper defaults, broker execution, risk checks, or live trading until separately promoted with broader validation.

## D084: Optimizer long runs may early-stop after enough target hits
Status: accepted
Date: 2026-05-07

Decision:
Research optimizer long runs may preload the sampled local K-line bars and stop early after a configured number of target-qualified candidates. This improves iteration speed but remains research-only: it must report actual trials, requested trials, target-hit count, sampled symbols, and target metrics, and must not change strategy defaults, dashboard defaults, broker execution, risk checks, or live trading.

## D085: 30m 2pct candidate is strong-pool only until broader validation passes
Status: accepted
Date: 2026-05-07

Decision:
The current 30m stable 2% return candidate must be described as a strong-pool research candidate, not a whole-market stable strategy. Multi-seed validation must report both strong-pool and all-market results before promotion. If all-market validation fails, improve the stock-selection layer and keep the candidate research-only; do not change strategy defaults, dashboard defaults, paper defaults, broker execution, risk checks, or live trading.

## D086: 30m short-quick requires an elite preselection layer
Status: accepted
Date: 2026-05-07

Decision:
30m short-quick research should treat the stock-selection layer as part of the strategy. The current 2%+ candidate is valid only when preceded by an elite daily-strength filter that keeps the narrow top-ranked pool; widening the pool past the tested Top 15 degrades target performance. This remains research-only and must not change dashboard defaults, paper defaults, broker execution, risk checks, or live trading.

## D087: Elite pool reports must explain inclusion reasons
Status: accepted
Date: 2026-05-07

Decision:
The elite preselection layer must output an explainable daily ranking report before any 30m short-quick candidate is considered. The report should show local-cache strength components, sector context, leader status, and inclusion reasons. This remains research-only and must not trigger orders, change dashboard defaults, paper defaults, broker execution, risk checks, or live trading.

## D088: Daily plan shows elite pool as research context only
Status: accepted
Date: 2026-05-07

Decision:
The daily plan dashboard may display the 30m elite preselection pool before operation planning, but it must remain research context only. Showing an elite candidate must not automatically create a daily plan item, execute paper orders, change strategy defaults, bypass risk checks, or enable live trading.

## D089: 60m short-quick uses the same elite-pool boundary as 30m
Status: accepted
Date: 2026-05-07

Decision:
60m short-quick optimization should follow the 30m pattern: first validate on elite and strong preselection pools, then stress-test all-market. The current 60m return candidate improves average return above 2% but must remain strength-pool-preferred because all-market validation has only partial target pass rate. It must not change strategy defaults, dashboard defaults, paper defaults, broker execution, risk checks, or live trading.

## D090: 5pct intraday return candidates require pool-specific labels
Status: accepted
Date: 2026-05-08

Decision:
Intraday 5% return candidates must be labeled by the exact validation pool that passed. The current 30m high-coverage candidate passes only the elite pool and fails the 5% target on strong/all-market validation; the current 60m search did not pass the strict 5% guardrail. These candidates remain research-only and must not change strategy defaults, dashboard defaults, paper defaults, broker execution, risk checks, or live trading.

## D091: 30m 5pct candidate is capped at Top 8 elite pool
Status: accepted
Date: 2026-05-08

Decision:
The current 30m 5% return candidate must be paired with an explicit elite pool width cap. Local pool-width sweep shows Top 6 and Top 8 pass the 5%/55%/4-trade guardrail, while Top 10 and wider pools fail. Treat Top 8 as the current maximum research pool for this candidate; widening requires a new validation pass and must not change strategy defaults, paper defaults, broker execution, risk checks, or live trading.

## D092: Daily plan defaults to the 30m Top 8 5pct pool
Status: accepted
Date: 2026-05-08

Decision:
The `/daily-plan/elite-pool` API and daily-plan dashboard should default the 30m elite pool to Top 8 and label it as the 30m 5% candidate applicable pool. The panel remains research-only context and must not create daily plan items automatically, execute paper orders, change strategy defaults, bypass risk checks, or enable live trading.

## D093: Elite pool actions require manual confirmation
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan may include Top 8 elite-pool stocks in the tomorrow action list as `30m精英池观察`, linking to the 30m `short_quick_v1` chart. These actions are only pending research suggestions until manually confirmed and must not be auto-saved, auto-executed, bypass risk checks, or enable live trading.

## D094: Elite pool actionability requires latest buy signal
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan should label an elite-pool row as actionable only when the latest 30m `short_quick_v1` signal is a buy. Otherwise it remains `30m精英池观察`. This label is research-only, requires manual confirmation before saving a plan item, and must not auto-execute orders, bypass risk checks, or enable live trading.

## D095: Buy-trigger actions rank before observation actions
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan should sort elite-pool actions so `30m买点待确认` rows appear before non-trigger observation rows. Sorting is presentation-only and must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D096: Elite buy trigger must be on the latest 30m bar
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan should only label an elite-pool row as `30m买点待确认` when the latest 30m `short_quick_v1` buy signal time exactly matches the latest available 30m K-line time. Older buy signals must remain observation-only to avoid stale action prompts. This remains research-only and must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D097: Elite buy prompts show chase distance
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan `30m买点待确认` prompts should show trigger price, latest 30m close, and latest-price deviation from trigger price so manual review can detect chasing risk. This is display-only research context and must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D098: Elite buy prompt flags chase risk above 1.5pct
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan should label a fresh elite-pool buy prompt as `30m追高风险` when latest 30m close is more than 1.5% above the trigger price. This is a manual review warning only and must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D099: Chase-risk actions rank below clean buy triggers
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan should rank `30m买点待确认` rows before `30m追高风险` rows, and both before ordinary observation rows. This ranking is display-only and must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D100: Chase-risk actions cannot be directly confirmed
Status: accepted
Date: 2026-05-08

Decision:
Daily-plan `30m追高风险` rows should not show direct confirm, executed, hit, or miss buttons. They should remain observation-only unless manually rejected, preventing chase-risk prompts from being accidentally promoted to actionable plan items. This must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D101: Clean buy prompts show risk summary before confirmation
Status: accepted
Date: 2026-05-09

Decision:
Daily-plan fresh 30m elite buy prompts should show available cash, single-symbol position cap amount, and whether the symbol is already held before manual confirmation. This summary is display-only and must not auto-save plan items, auto-execute orders, bypass risk checks, or enable live trading.

## D102: Elite buy risk summary uses display-only chips
Status: accepted
Date: 2026-05-09

Decision:
Daily-plan fresh 30m elite buy risk context should be rendered as separate display-only chips instead of being embedded in the reason sentence. These chips must not change strategy signals, plan persistence, execution permissions, risk checks, broker behavior, or live trading.

## D103: Elite buy sizing hint is display-only
Status: accepted
Date: 2026-05-09

Decision:
Daily-plan fresh 30m elite buy prompts may show a suggested position amount and 100-share-lot quantity estimated from Paper cash, single-symbol cap, total-position cap, max order quantity, current holding value, and latest 30m price. This sizing hint is display-only and must not create orders, change saved plan status, bypass risk checks, alter broker execution, or enable live trading.

## D104: Daily-plan action filters are presentation-only
Status: accepted
Date: 2026-05-09

Decision:
The daily-plan operation list may be filtered by all, clean 30m buy prompts, chase-risk prompts, or observation rows through URL query state. Filtering is presentation-only and must not change action generation, ranking, saved plan state, strategy signals, risk checks, broker execution, or live trading.

## D105: Daily-plan buy focus entry is navigation-only
Status: accepted
Date: 2026-05-09

Decision:
Daily-plan may show a focused navigation link to the first clean 30m buy prompt's trading panel. This entry is navigation-only and must not confirm plan items, execute orders, change strategy signals, bypass risk checks, alter broker behavior, or enable live trading.

## D106: Trading buy focus is visual-only
Status: accepted
Date: 2026-05-09

Decision:
The trading page may use `focus=buy` to visually highlight the chart deck and latest current-strategy buy marker. This focus state is visual-only and must not change strategy output, signal ranking, order defaults, plan confirmation, risk checks, broker execution, or live trading.

## D107: Trading buy checklist is display-only
Status: accepted
Date: 2026-05-09

Decision:
The trading execution rail may show a buy-point checklist with latest current-strategy buy signal, latest price deviation, chase-risk state, suggested Paper position amount, suggested 100-share-lot quantity, and current holding state. This checklist is display-only and must not fill orders, confirm plans, change strategy signals, bypass risk checks, alter broker execution, or enable live trading.

## D108: Chase-risk buy prompts hide paper execution button
Status: accepted
Date: 2026-05-09

Decision:
When the trading buy checklist marks the latest current-strategy buy signal as chase-risk, the execution rail should hide the Paper execute-latest-signal button and show an observation warning instead. This is a UI safety gate only and must not change strategy signals, risk module rules, broker adapters, saved plan state, or live trading.

## D109: Execution UI safety gates need lightweight tests
Status: accepted
Date: 2026-05-09

Decision:
Execution-rail UI safety gates that hide Paper execution controls should be backed by lightweight frontend tests around pure decision helpers. These tests protect UI behavior only and must not replace server-side risk checks, broker safeguards, audit logs, or live-trading approval gates.

## D110: Unified checks include frontend safety tests
Status: accepted
Date: 2026-05-09

Decision:
The root all-checks command should run frontend safety tests before the frontend build so UI execution-gate regressions are caught by the same local and CI entrypoint. This does not replace backend risk tests, broker safety, audit logging, or live-trading approval gates.

## D111: Frontend chase-risk threshold has one source
Status: accepted
Date: 2026-05-09

Decision:
The frontend buy chase-risk threshold should be defined once in a shared trading policy module and imported by daily-plan and trading pages. The current threshold remains 1.5%; changing it must remain a display/UI-safety behavior change only unless separately wired into backend risk rules.

## D112: Frontend suggested buy sizing has one source
Status: accepted
Date: 2026-05-09

Decision:
Frontend suggested buy amount and quantity should be computed by one shared pure function using Paper cash, single-symbol cap, total-position cap, max order quantity, existing holding value, latest price, and 100-share lot rounding. This remains display-only and must not fill orders, bypass backend risk checks, alter broker execution, or enable live trading.

## D113: Buy checklist stays pinned in execution rail
Status: accepted
Date: 2026-05-09

Decision:
The trading execution rail should show the buy-point checklist near the top of the rail independent of the active tab. This improves operator visibility only and must not change signal generation, suggested sizing, UI execution gates, risk checks, broker execution, or live trading.

## D114: Pinned buy checklist uses compact operator density
Status: accepted
Date: 2026-05-09

Decision:
The pinned trading buy checklist should use compact operator-style density so it remains visible without consuming too much execution-rail space. This is presentation-only and must not change checklist content, chase-risk gating, suggested sizing, risk checks, broker execution, or live trading.

## D115: Default trading view prioritizes market chart
Status: accepted
Date: 2026-05-09

Decision:
The default `/trading` page should keep the operator's market monitor, K-line chart, order book, and buy/sell markers as the primary view. Buy-point checklist details may appear in the 下单 rail tab, but should not be pinned above the default 盘口 view. This supersedes D113's always-pinned checklist placement while keeping checklist content display-only and preserving chase-risk UI safety gates.

## D116: 60m and day targets must exceed 30m
Status: accepted
Date: 2026-05-10

Decision:
Strategy optimization targets now require 30m average return >= 5%, 60m >= 6.5%, and day >= 8%, with win-rate, minimum-trade, and holding-time guardrails. A 60m or day candidate must not be promoted if it only shows high return through too few trades, weak coverage, or average holding beyond the period target. This remains research-only and must not change broker execution, risk checks, Paper order behavior, or live trading.

## D117: 60m optimization must solve sample size before promotion
Status: accepted
Date: 2026-05-10

Decision:
A 60m strategy candidate may use a sample-priority high-return search profile to increase trade frequency, but it still must meet the 6.5% average return, 58% win rate, minimum trade count, and holding-time targets before promotion. Improving trade frequency alone is not sufficient to change dashboard defaults, Paper execution behavior, risk checks, broker adapters, or live trading.

## D118: Market regime filters are optimizer-only until validated
Status: accepted
Date: 2026-05-10

Decision:
Market/index regime filters may be used inside strategy optimizer entry filters to research whether A-share index context improves candidate quality. They must remain research-only and must not change dashboard default signals, Paper execution behavior, risk checks, broker adapters, or live trading unless a candidate meets the period return, win-rate, sample-size, and holding-time guardrails.

## D119: Breakout-retest entry remains research-only until validated
Status: accepted
Date: 2026-05-10

Decision:
`short_quick_v1` may expose optional breakout-retest entry parameters for optimizer research, but they default off and must not change dashboard default signals, Paper execution behavior, risk checks, broker adapters, or live trading until the candidate meets period return, win-rate, sample-size, and holding-time guardrails.

## D120: Ignition-continuation setup needs sample validation
Status: accepted
Date: 2026-05-10

Decision:
A prior-session volume/price ignition setup may be searched for 60m continuation candidates, but it must remain research-only until it meets the period return, win-rate, minimum-trade, coverage, and holding-time guardrails. High return with very few trades is not enough to change dashboard defaults, Paper execution, risk checks, broker adapters, or live trading.

## D121: Daily ignition pool is research-only
Status: accepted
Date: 2026-05-10

Decision:
Daily ignition candidate pools may rank local-cache symbols by latest daily candle return, volume expansion, and close strength for intraday continuation research. The pool must remain research-only and must not change dashboard defaults, Paper execution, risk checks, broker adapters, or live trading unless downstream period validation meets return, win-rate, sample-size, coverage, and holding-time guardrails.

## D122: 30m elite Top 12 candidate remains research-only
Status: accepted
Date: 2026-05-11

Decision:
The 30m `optimized_30m_elite_top12_candidate` may be kept as the current strongest short-quick research candidate for a ranked elite pool, but it must remain research-only because validation still fails once the pool expands to Top 15. It must not change dashboard defaults, Paper execution behavior, risk checks, broker adapters, QMT, or live trading until wider-pool or out-of-sample validation passes.

## D123: Daily plan elite pool uses dynamic Top 12 research list
Status: accepted
Date: 2026-05-12

Decision:
The daily plan may display the 30m `optimized_30m_elite_top12_candidate` as a dynamic Top 12 research pool ranked from the latest local daily-bar cache. This means the selected symbols can change after cache updates, but it is not a scheduler, not an execution trigger, and must not change Paper broker behavior, risk checks, QMT, or live trading.

## D124: Daily Top 12 refresh is manual and cache-based
Status: accepted
Date: 2026-05-12

Decision:
The daily plan may expose a manual refresh button that warms local market-data cache for monitored symbols before re-ranking the 30m elite Top 12 pool. The refresh must require user action, use existing cache warm endpoints, and remain research-only; it must not schedule autonomous selection, place orders, bypass risk checks, or enable QMT/live trading.

## D125: 60m needs independent structure, not 30m parameter migration
Status: accepted
Date: 2026-05-12

Decision:
60m strategies should keep the same validation discipline as 30m but must not be promoted by directly migrating the 30m Top12 parameters. Current 60m tests fail the 6.5% return/sample/holding guardrails, so 60m needs a separate entry/exit structure before daily-plan or dashboard defaults change.

## D126: 60m confirmed-swing profile is research-only
Status: accepted
Date: 2026-05-12

Decision:
The `60m-confirmed-swing` optimizer profile may be used to research stronger 60m confirmation setups, but current results are high-return and too low-sample. It must remain research-only and must not change daily-plan, dashboard defaults, Paper execution, risk checks, QMT, or live trading until it meets the 60m return/sample/win-rate/holding guardrails.

## D127: 60m parameter-space widening is insufficient
Status: accepted
Date: 2026-05-12

Decision:
The `60m-sample-swing` search shows that simply loosening 60m parameter ranges does not solve sample count or return quality. Future 60m optimization should change the signal structure itself before promotion; do not keep widening parameter ranges as if that alone can meet the 60m guardrails.

## D128: 60m swing-pullback structure is promising but not promoted
Status: accepted
Date: 2026-05-12

Decision:
The dedicated `swing_pullback_60m` structure is allowed as a research strategy because it improves 60m win rate and drawdown versus prior parameter-only searches, but it still fails the 6.5% return and 2-trade sample guardrails. It must remain research-only and must not change daily-plan, dashboard defaults, Paper execution, risk checks, QMT, or live trading until it meets the 60m targets.

## D129: 60m loosening trend gates did not solve sample quality
Status: accepted
Date: 2026-05-12

Decision:
Loosening daily trend and 60m trend gates inside `swing_pullback_60m` did not improve usable sample size and worsened holding-time quality. Future 60m work should focus on exit/holding mechanics or a different setup family rather than further loosening the same trend gates.

## D130: 60m exits solved sample and holding, not return
Status: accepted
Date: 2026-05-12

Decision:
The `swing_pullback_60m` time-stop and MACD weakness exits can bring average trades and holding time into the 60m guardrail range, but current return remains below target. Future 60m work should combine the stricter high-return entry filters with the new faster exits instead of further tightening exits alone.

## D131: 60m swing-pullback has a return/sample tradeoff
Status: accepted
Date: 2026-05-12

Decision:
The current `swing_pullback_60m` family cannot meet the 60m guardrails by parameter tuning alone: stricter entries improve return but lose sample size, while looser sample-oriented entries reduce return and win rate. Future 60m optimization should test a different entry family, such as breakout-retest or relative-strength continuation, instead of further tuning swing-pullback parameters.

## D132: IPO report bot delivery is notification-only
Status: accepted
Date: 2026-05-12

Decision:
IPO subscription reports may be sent to a configured phone bot webhook as complete Markdown, but this is notification-only and research-only. Bot delivery must not place orders, trigger subscriptions, enable QMT/live trading, or bypass broker/risk controls. Missing webhook configuration must fail safe with `not_configured` and no network call.

## D133: 60m relative-continuation profile is not enough
Status: accepted
Date: 2026-05-12

Decision:
The `60m-relative-continuation` profile may remain as a research search space, but current strong/elite validation does not meet 60m return or trade-count guardrails. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should test a stronger stock-selection layer or a different signal family before promotion.

## D134: 60m ultra-short pool is research-only
Status: accepted
Date: 2026-05-12

Decision:
The 60m ultra-short pool may rank symbols using local cached daily and 60m data plus relative strength against 000001.SH, but it is a research-only stock-selection layer. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading until paired strategy validation meets 60m return, win-rate, sample-size, and holding-time guardrails.

## D135: 60m frequency mode solves triggers but not expectancy
Status: accepted
Date: 2026-05-12

Decision:
The `60m-frequency` profile and `loose` entry-filter mode can raise 60m trade frequency on the ultra-short pool, but current expectancy remains too weak and drawdown too high. Future 60m work should add quality gates to the high-frequency trigger set instead of further loosening entries. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D136: 60m quality filters improve risk but not target return
Status: accepted
Date: 2026-05-12

Decision:
The 60m `quality` entry-filter mode may be used for research because it can reduce weak high-frequency trades and surface lower-drawdown candidates, but current returns remain far below the 6.5% 60m target. Future 60m work should adjust profit-taking and exit structure, not promote quality-filtered frequency candidates. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D137: 60m runner exits improve payoff but lose sample count
Status: accepted
Date: 2026-05-12

Decision:
The `short_quick_v1` runner exit mode and `60m-runner-exit` search profile may remain research tools, but current validation improves payoff per winning trade at the cost of too few closed trades. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should combine higher sample entries with controlled runner exits instead of promoting runner-only candidates.

## D138: 60m frequency-runner confirms entry quality is the bottleneck
Status: accepted
Date: 2026-05-12

Decision:
Combining high-frequency 60m entries with runner exits can produce enough trades and acceptable holding time, but current return and win rate remain below target. Future 60m work should improve entry selection or stock-pool scoring rather than only changing exits. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D139: 60m continuation pool improves win rate but not target return
Status: accepted
Date: 2026-05-12

Decision:
The stricter `ultra60` continuation pool may remain the research stock-selection gate for 60m optimization because it improves win rate and keeps enough trades, but current return remains far below target. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should add a different entry family or pre-breakout setup, not only tighten the same continuation pool.

## D140: 60m secondary-start entry is too sparse currently
Status: accepted
Date: 2026-05-12

Decision:
The optional `short_quick_v1` secondary-start entry and `60m-secondary-start` optimizer profile may remain research tools, but current strict ultra60 validation has too few trades and low win rate. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should measure entry families by per-symbol trade distribution before adding more entry conditions.

## D141: 60m entry-family diagnostics favor pullback reclaim but remain weak
Status: accepted
Date: 2026-05-13

Decision:
The 60m entry-family diagnostic shows `pullback_reclaim` is currently the least-bad family on the strict ultra60 pool, but all tested entry families remain far below the 6.5% return target. It must remain research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should tune `pullback_reclaim` specifically or add stronger post-entry filters instead of treating all entry families equally.

## D142: 60m pullback-reclaim tuning improves quality but not return target
Status: accepted
Date: 2026-05-13

Decision:
The dedicated `60m-pullback-reclaim` profile may remain the preferred 60m research entry family because it improves win rate and return over the generic diagnostic, but it still fails the 6.5% return target. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should add regime/sector catalyst filters or reduce losing trades, not merely widen pullback-reclaim parameter ranges.

## D143: 60m sector sync is useful but not sufficient
Status: accepted
Date: 2026-05-13

Decision:
The `ultra60` sector-synchronization gate may remain in the research stock pool because it ensures candidates come from active sector clusters, but current validation only marginally improves 60m pullback-reclaim returns and remains far below target. It must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future 60m work should focus on reducing loser size or changing exit payoff structure, not only adding more pool filters.

## D144: Tight 60m stop control cuts winners too much
Status: accepted
Date: 2026-05-13

Decision:
The `60m-pullback-risk-control` profile shows that simply tightening stops and earlier trailing exits worsens 60m pullback-reclaim expectancy. It may remain as a failed research profile, but future 60m work should not keep compressing stop/exit windows as the primary path. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D145: Pure 60m profit-runner exits are too sparse
Status: accepted
Date: 2026-05-13

Decision:
The `60m-pullback-profit-runner` profile can improve payoff on a small number of trades, but it drops sample size below the 60m guardrail. It may remain research-only, but future 60m work should test split exits or staged profit-taking rather than a pure long-runner exit. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D146: 60m main-wave start has payoff but not enough samples
Status: accepted
Date: 2026-05-13

Decision:
The new `main_wave_start_60m` strategy is the first 60m research family to show target-level payoff, but current triggers are too sparse and holding is slightly over the 6-day guardrail. It must remain research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading. Future work should widen this strategy's trigger frequency while preserving the compressed-breakout main-wave structure.

## D147: 60m main-wave trigger widening did not fix sample count
Status: accepted
Date: 2026-05-13

Decision:
Widening `main_wave_start_60m` trigger conditions keeps high payoff but does not increase sample count on the current 4-symbol sector-synced ultra60 pool. The strategy remains research-only. Future work should expand the main-wave scan universe or add a dedicated main-wave pool instead of only widening trigger parameters. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D148: 60m main-wave pool improves coverage but exposes strategy weakness
Status: accepted
Date: 2026-05-13

Decision:
The `mainwave60` pool may remain as a research-only stock-selection universe for 60m main-wave setup scans because it broadens candidates beyond the strict sector-synced ultra60 pool. However, validation shows the current `main_wave_start_60m` rule loses payoff when sample coverage improves, so future work should redesign the entry/exit structure rather than only expanding the pool. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D149: Confirmed 60m main-wave entry restores payoff but is too sparse
Status: accepted
Date: 2026-05-13

Decision:
The `main_wave_start_60m` confirmation-style entry should remain research-only because it restores high payoff by requiring breakout, retest, and renewed confirmation, but current validation has too few closed trades. Future 60m work should add a semi-confirmed entry path or expand eligible setup detection while preserving failed-retest rejection. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D150: Semi-confirmed 60m main-wave entries do not solve sparse samples
Status: accepted
Date: 2026-05-13

Decision:
Optional semi-confirmation may remain as a research-only branch in `main_wave_start_60m`, but current validation shows it does not materially increase closed trades on the `mainwave60` pool. Future 60m work should diagnose which gate removes most candidates across compression, breakout, volume, MACD, and entry filters before adding more entry variants. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D151: 60m main-wave sample loss is mainly the shared quality filter
Status: accepted
Date: 2026-05-14

Decision:
The 60m main-wave diagnostic shows the strategy itself can produce more candidate entries, but the shared `quality` entry filter removes most of them. Future 60m main-wave optimization should use a main-wave-specific entry filter or tune the existing filter thresholds before adding more entry shapes. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D152: Main-wave-specific entry filters alone do not fix 60m sample coverage
Status: accepted
Date: 2026-05-14

Decision:
The `mainwave` entry-filter mode may remain as a research-only filter set for 60m main-wave optimization because it avoids the shared quality-score gate. However, validation still selects sparse high-payoff candidates, so future work should make the optimizer objective more sample-aware or require active-case coverage before ranking candidates. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D153: Sample-aware optimizer exposes weak 60m main-wave expectancy
Status: accepted
Date: 2026-05-14

Decision:
The 60m optimizer should penalize low closed-trade counts and low active-case coverage strongly enough that sparse high-return candidates do not rank first. With sample-aware scoring, `main_wave_start_60m` has adequate coverage but weak return and win rate, so future work should improve exits and losing-trade control rather than chasing sparse high-payoff entries. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D154: 60m main-wave improves but still lacks target return
Status: accepted
Date: 2026-05-14

Decision:
Early-failure exit support and sample-scaled optimizer scoring improve the 60m main-wave research result, but the best credible candidate remains below the 6.5% target. Future work should focus on entry-quality improvement or staged profit-taking rather than relying on early-failure exits alone. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D155: Profit-lock exits do not materially improve 60m main-wave target return
Status: accepted
Date: 2026-05-14

Decision:
Optional profit-lock exits may remain as a research-only risk-control feature, but current 60m main-wave validation shows they do not materially raise return toward the 6.5% target. Future work should prioritize entry-quality filtering, sector/regime selection, or a different 60m main-wave entry structure over additional exit refinements. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D156: 60m main-wave regime filtering remains too sparse
Status: accepted
Date: 2026-05-14

Decision:
The `mainwave_regime` entry-filter mode may remain as a research-only environment filter for 60m main-wave optimization, but current validation shows it improves apparent payoff by reducing sample size rather than producing a robust promoted strategy. Future 60m work should change the entry structure or pool construction instead of adding stricter regime gates. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D157: 60m continuation entries improve sample but not expectancy
Status: accepted
Date: 2026-05-14

Decision:
The optional continuation-entry branch may remain as a research-only structure in `main_wave_start_60m` because it increases 60m sample coverage, but current validation shows it does not produce enough return or win rate. Future 60m work should avoid adding more entry variants to the same compressed-breakout family and instead test a separate stock-pool/ranking or daily-to-60m regime selection layer. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D158: Daily-strength-first 60m pool does not fix main-wave expectancy
Status: accepted
Date: 2026-05-14

Decision:
The `daily60` symbol filter may remain as a research-only pool selector because it separates daily strength stock selection from 60m entry timing. Current validation shows the 60m `main_wave_start_60m` entry/exit family still has weak expectancy even when selected from daily-strength leaders, so future work should test a different 60m strategy family or a stricter daily event catalyst layer rather than continuing the same main-wave-start optimizer. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D159: Reversal-confirmed 60m pullback improves quality but not target return
Status: accepted
Date: 2026-05-14

Decision:
The `60m-reversal-pullback` profile and optional reversal-confirmation gates may remain as a research-only 60m strategy family because they improve win rate and average return versus the previous main-wave-start family. However, current validation still misses the 6.5% 60m target, so future work should tune this new family rather than return to `main_wave_start_60m`. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D160: 60m reversal runner raises payoff but loses sample
Status: accepted
Date: 2026-05-14

Decision:
The `60m-reversal-runner` profile may remain research-only because it tests higher-payoff exits for the reversal-confirmed pullback family. Current validation shows it slightly improves average return but drops sample coverage below guardrails, so future work should improve pool coverage or add a balanced runner profile rather than simply raising targets further. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D161: Balanced reversal runner restores sample but lowers return
Status: accepted
Date: 2026-05-14

Decision:
The `60m-reversal-balanced-runner` profile may remain research-only, but current validation shows the balanced exit search restores sample count at the cost of lower return. Future work should not keep interpolating between runner exit windows; it should improve the candidate pool or add a catalyst/relative-strength gate before entry. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D162: Catalyst entry filter is too restrictive for 60m reversal pullback
Status: accepted
Date: 2026-05-14

Decision:
The `catalyst` entry-filter mode may remain research-only, but current validation shows it reduces both sample count and return for `swing_pullback_60m`. Future work should not apply strict relative-strength/context filters as a late entry filter for this family; instead, relative strength should be handled earlier in pool construction or relaxed into a ranking score. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D163: Relative-strength pool ranking improves 60m return but is still sparse
Status: accepted
Date: 2026-05-14

Decision:
The `daily60rs` pool may remain research-only because moving relative strength into pool ranking materially improves 60m reversal-pullback return versus strict entry filtering. Current validation still fails sample guardrails, so future work should broaden the `daily60rs` pool or tune the objective for coverage while preserving the relative-strength ranking approach. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D164: Wider relative-strength pool restores samples but loses return
Status: accepted
Date: 2026-05-14

Decision:
The `daily60rswide` pool may remain research-only as a coverage experiment, but current validation shows broadening the relative-strength pool restores sample count while losing most of the return edge. Future work should not simply widen the pool further; it should keep the narrower `daily60rs` quality edge and improve sample count through search objective/validation aggregation or a second qualified setup family. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D165: Sample-aware objective cannot by itself solve 60m reversal sparsity
Status: accepted
Date: 2026-05-14

Decision:
The 60m optimizer may keep a medium closed-trade shortfall penalty because it reduces over-ranking of sparse high-return candidates, but current validation shows objective tuning alone does not reach both return and sample targets on `daily60rs`. Future work should add a second qualified setup family or broaden validation aggregation without losing the `daily60rs` relative-strength edge, rather than only changing the scoring formula. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D166: 60m reclaim combo increases setup variety but lowers expectancy
Status: accepted
Date: 2026-05-14

Decision:
The optional `reclaim` setup family may remain research-only inside `swing_pullback_60m`, but current validation shows adding MA13/MA34 reclaim entries to the 60m reversal-pullback family lowers return and win rate instead of solving the 6.5% target. Future 60m work should avoid adding more similar reclaim/pullback variants and should instead change the stock selection layer or use a different strategy family. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D167: Narrow relative-strength pullback pool lowers 60m coverage and return
Status: accepted
Date: 2026-05-15

Decision:
The `daily60rsfocus` pool may remain research-only as a stricter stock-selection experiment, but current validation shows forcing positive relative strength plus a high-level pullback/rebound shape reduces coverage and does not restore the 60m return target. Future 60m work should not keep narrowing the same relative-strength pool; it should test a different signal family or add multi-run validation before optimizing further. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D168: Volume-breakout retest 60m family solves sample but not expectancy
Status: accepted
Date: 2026-05-15

Decision:
The `volume_retest_60m` strategy may remain research-only because it tests a distinct 60m signal family: volume breakout, retest hold, and restart confirmation. Current validation shows this structure produces enough coverage but weak average return and no qualified cases, so future work should improve exit/payoff logic or add profit-distribution diagnostics before further parameter search. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D169: 60m volume-retest weakness is entry follow-through, not only exits
Status: accepted
Date: 2026-05-15

Decision:
The 60m return-distribution diagnostic shows `volume_retest_60m` is primarily hurt by weak post-entry follow-through and large adverse excursion: over half of trades fail to reach 3% MFE and over half suffer at least 2.5% MAE. Future work should tighten restart quality, trend acceleration, or entry timing before trying more exit-only tuning. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D170: Tightened volume-retest entry improves 60m return but still leaves adverse excursion
Status: accepted
Date: 2026-05-15

Decision:
Adding restart-body, retest-rebound, and post-breakout close-hold gates to `volume_retest_60m` improves average return and win rate but does not solve the core problem: too many trades still suffer deep adverse excursion and sample count drops below the 2-trade guardrail. Future work should not only keep tightening the same confirmation gates; it should add a pre-entry trend acceleration or market/sector synchronization condition before the volume-retest setup. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D171: Market and sector sync helps 60m volume-retest but does not solve expectancy
Status: accepted
Date: 2026-05-15

Decision:
The `daily60rssync` pool may remain research-only because market/sector synchronization plus 60m trend acceleration improves `volume_retest_60m` average return and restores minimum sample count. However, current validation still fails the 6.5% target and leaves too many weak-follow-through/deep-adverse trades, so future work should add regime-aware stop/early failure control or switch to a different 60m payoff model rather than only tightening stock-pool selection further. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D172: Multi-timeframe early-warning framework becomes the preferred 60m research direction
Status: accepted
Date: 2026-05-15

Decision:
The project should treat main-wave research as a multi-timeframe sequence: week/day direction defines the pool, 5m/15m stabilization gives early warning, and 60m confirmation filters false starts. The first research-only scanner produced no candidates on current local cache, so future work should first expand 5m/15m cache coverage and then backtest the multi-timeframe candidates. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D173: Small-timeframe cache warming must stay explicit
Status: accepted
Date: 2026-05-15

Decision:
The multi-timeframe early-warning research may use Tencent or Eastmoney to warm 5m/15m caches, but this must remain an explicit research command guarded by `--allow-network`. Default scans and dashboard behavior must never silently call external行情源, and warming should target the research universe first before validating the strategy. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D174: Multi-timeframe scanner should choose the best small timeframe
Status: accepted
Date: 2026-05-16

Decision:
The multi-timeframe early-warning scanner must evaluate both 5m and 15m stabilization and choose the stronger passing small timeframe instead of always preferring 15m. Current refreshed cache shows 5m can identify early stabilization before 15m is ready, matching the user's observation that larger-cycle moves often start from smaller-timeframe stabilization. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D175: Multi-timeframe early pool is not yet an executable strategy
Status: accepted
Date: 2026-05-16

Decision:
The refreshed multi-timeframe early-warning pool may be used as an observation and research pool only. Validation across 30m, 60m, and day presets failed return, win-rate, and sample guardrails, so it must not be promoted to daily-plan defaults, Paper execution, or live/QMT trading. Future work should convert the pool into a timed entry/exit model and validate it before treating it as a strategy.

## D176: 5m early-start strategy solves sample count but not expectancy
Status: accepted
Date: 2026-05-16

Decision:
The `multi_timeframe_early_5m` strategy may remain research-only because it converts the user's smaller-timeframe early-stabilization idea into explicit paired buy/sell signals. First validation shows enough trades but weak expectancy and low win rate, so it must not be promoted to daily-plan defaults, Paper execution, QMT, or live trading. Future work should tighten entry quality and false-positive filters before tuning exits.

## D177: 60m confirmation alone is not enough for 5m early-start entries
Status: accepted
Date: 2026-05-16

Decision:
Same-symbol 60m confirmation may remain as a reusable research filter, but requiring 60m close above MA13 and non-weak 60m momentum did not improve the 5m early-start strategy after 60m cache was completed. It reduced sample count but kept expectancy weak, so future work should add higher-quality 5m trigger conditions or sector/index synchronization rather than relying only on 60m trend confirmation. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D178: Simple 5m platform breakout did not improve the early-start strategy
Status: accepted
Date: 2026-05-16

Decision:
The 5m platform-breakout gate may remain configurable for research, but the current validation shows requiring a recent-high breakout, stronger volume, and high close position worsens return and win rate versus the prior 60m-confirmed 5m setup. Future work should not assume "breakout above prior high" is sufficient; it should test sector/index synchronization, pullback-after-breakout entries, or better exit/payoff control. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D179: 5m breakout-retest confirmation is too sparse and still negative
Status: accepted
Date: 2026-05-16

Decision:
The 5m breakout-retest gate may remain configurable for research, but it should not become the default trading logic. Current validation shows waiting for breakout, retest hold, and rebound cuts samples sharply and still produces negative return. Future work should stop adding stricter 5m shape filters in isolation and instead test sector/index synchronization, broader candidate selection, or payoff/exit redesign. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D180: Sector/index sync helps pool hygiene but not 5m expectancy
Status: accepted
Date: 2026-05-16

Decision:
The project should keep market-index exclusion and expanded sector membership for the multi-timeframe research pool because indices should not be treated as tradable stock candidates and sector labels are needed for research. However, adding index/sector synchronization on top of the current 5m breakout-retest setup made 5m signals even sparser and still negative. Future work should not keep stacking entry filters on the same 5m setup; it should compare different exit/payoff models or widen/refresh candidate selection before further filtering. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D181: 5m exit/payoff tuning alone does not recover the current setup
Status: accepted
Date: 2026-05-16

Decision:
The 5m exit/payoff sweep may remain as a research tool, but the current early-start setup cannot be promoted based on exit tuning alone. A bounded 120-trial sweep found only a tiny positive best return with far too few trades. Future work should not keep tuning 5m exits on the same sparse entry; it should either broaden/refactor candidate selection, evaluate the better 60m rows, or design a different setup family. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D182: 60m positive-row focus improves sample but not edge
Status: accepted
Date: 2026-05-16

Decision:
The 60m multi-timeframe positive-row tuner may remain as a research tool, and the focused pool of `603986.SH`, `002008.SZ`, `600150.SH`, `300223.SZ`, `600699.SH`, and `002025.SZ` is useful for diagnostics. However, the first bounded sweep showed enough trades but weak win rate and low average return, so this 60m setup must not be promoted. Future work should diagnose losing trades and entry false positives before more parameter sweeps. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D183: 60m multi-timeframe setup needs entry timing and protective exits before more sweeps
Status: accepted
Date: 2026-05-16

Decision:
The 60m multi-timeframe positive-row setup may remain research-only because it creates enough samples and some favorable excursion, but current trade-path diagnosis shows weak win rate, high adverse excursion, and negative exit efficiency. Future work should test confirmation-after-breakout entries, earlier invalidation, breakeven/profit-protection, or partial exits before running larger parameter sweeps. This must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D184: Protective exits alone do not fix the 60m main-wave setup
Status: accepted
Date: 2026-05-16

Decision:
The 60m main-wave strategy should use intrabar high to recognize available profit for breakeven, trailing, and profit-lock exits, because close-only peak tracking underestimates real favorable excursion. However, the protective-exit sweep did not reach the 60m target and still shows many deep-adverse trades, so future work should redesign the entry trigger around stronger confirmation or pullback-quality filters rather than only tightening exits. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D185: Retest rebound confirmation improves 60m quality but is still not enough
Status: accepted
Date: 2026-05-16

Decision:
The 60m main-wave setup should keep retest-rebound confirmation as a research parameter because requiring rebound after retest improved win rate, drawdown, and average return versus the prior multi-timeframe 60m row. However, the best combined entry-confirmation plus protective-exit result still only reached 2.91% average return and missed the 60m target, so it must not be promoted. Future work should either add broader symbol/regime selection, redesign payoff for partial/runner exits, or test a different main-wave entry family instead of only tightening the same retest trigger. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D186: Broad sector-strength expansion worsens the current 60m setup
Status: accepted
Date: 2026-05-16

Decision:
The sector-strength pool may remain a research tool for explaining broad板块热度, but the current 60m main-wave entry-confirmation strategy should not be expanded directly to a broader sector-strength pool. Validation showed return and win rate deteriorate as the pool widens, so future work should not assume broader hot-sector coverage improves this technical setup. The next improvement should either keep a narrow event/technical pool, add a stronger per-symbol setup classifier, or split strategies by symbol/sector behavior. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, risk checks, QMT, or live trading.

## D187: Per-symbol fit classification is useful but not enough for promotion
Status: accepted
Date: 2026-05-17

Decision:
The 60m strategy research should keep per-symbol fit classification because it identifies a narrow set of symbols where the current main-wave setup behaves materially better than broad sector expansion. Current fit symbols are `002008.SZ`, `002025.SZ`, and `300395.SZ`, with stronger win rate and drawdown control, but average return remains below the 60m target. Future work should use the fit pool for payoff/runner redesign or separate symbol-specific setup families, not promote it to daily-plan defaults, Paper execution, QMT, or live trading.

## D188: Fit-pool runner reaches 60m target but needs out-of-sample validation
Status: accepted
Date: 2026-05-17

Decision:
The 60m fit-pool runner configuration may become the leading research candidate because it reached the 60m return, win-rate, trade-count, drawdown, and holding-time guardrails on the fit symbols `002008.SZ`, `002025.SZ`, and `300395.SZ`. However, it must remain research-only until validated on out-of-sample symbols/time windows and reviewed for overfitting, because the same strategy failed broad sector expansion. Do not promote it to daily-plan defaults, Paper execution, QMT, or live trading until separate validation passes.

## D189: Micro-to-macro lead-lag must be validated separately from returns
Status: accepted
Date: 2026-05-17

Decision:
The project should explicitly test whether 5m/15m anomalies lead 30m/60m/day moves before turning the idea into entries. The first 5m-to-60m lead-lag validation found measurable upside lead coverage but weak downside coverage, so the concept should remain a research signal layer and not become an executable strategy by itself. Future work should improve early-event definitions and then connect validated lead signals back into 60m/day strategy scoring only after out-of-sample validation.

## D190: 15m-to-60m is the leading micro-to-macro research path
Status: accepted
Date: 2026-05-17

Decision:
For the current cache and event definitions, `15m->60m` is the strongest lead-lag path, while direct `5m/15m->day` coverage is too weak. Future research should prioritize using 15m early-warning signals as an entry-quality layer for 60m main-wave candidates before attempting day-level prediction. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading until out-of-sample validation passes.

## D191: 15m early warning should not be a hard 60m entry gate yet
Status: accepted
Date: 2026-05-17

Decision:
The 15m lead-context filter can remain as research instrumentation, but it should not be promoted as a hard gate for 60m main-wave entries. Current validation improves apparent payoff only by cutting sample count too aggressively and extending holding time beyond the 60m guardrail. Future work should turn 15m early warning into a score/rank boost or pool selector instead of requiring it on every 60m entry. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D192: 15m early warning is a ranking boost for 60m setup pools
Status: accepted
Date: 2026-05-19

Decision:
15m early-warning should be used as a soft ranking boost in the 60m main-wave research pool, not as a mandatory entry gate. This keeps the user's micro-to-macro idea in candidate selection while avoiding the sample collapse observed in hard-filter validation. The signal remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading until separate out-of-sample validation passes.

## D193: 15m-weighted 60m pool is observation-only after validation
Status: accepted
Date: 2026-05-19

Decision:
The 15m-weighted 60m main-wave pool should remain an observation/ranking pool, not the execution universe for the current 60m fit-runner strategy. Validation across Top3/6/9/12 widths failed return, win-rate, and trade-count guardrails and performed materially worse than the old narrow fit-pool. Future work should combine 15m lead scoring with per-symbol fit classification or out-of-sample split testing instead of directly replacing the fit pool. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D194: Fit plus 15m lead intersection is too sparse for execution
Status: accepted
Date: 2026-05-19

Decision:
The intersection of per-symbol 60m fit classification and 15m lead scoring should remain research-only because the current strict intersection is empty and the loose watch intersection has only one symbol and one trade. Future work should use out-of-sample validation on the old fit-pool runner first, or expand the fit classifier with more data before relying on the 15m lead intersection. This must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D195: 60m fit-runner OOS is promising but unproven
Status: accepted
Date: 2026-05-19

Decision:
The 60m fit-pool runner should remain the leading research candidate but still cannot be promoted. Time-split and watch-symbol OOS checks kept positive returns and high win rates, but both failed sample-count guardrails, so the current evidence is too sparse to rule out overfitting. Future work should expand historical minute coverage or broaden a fit-compatible symbol set before changing dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D196: Expanded 60m fit-compatible pools dilute runner payoff
Status: accepted
Date: 2026-05-19

Decision:
The leading 60m fit-runner should not be expanded from the current fit-only pool into watch or broader compatible pools yet. Validation showed expanded pools increased symbol count but fell below the 60m target, while the original fit-only pool remained the only target-met result. Future work should improve the classifier or add more historical data before broadening the execution universe. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D197: 60m fit classification must match the active runner artifact
Status: accepted
Date: 2026-05-19

Decision:
The 60m per-symbol fit classifier must use the same active runner artifact being validated, not an older pre-runner parameter artifact. Runner-specific classification improves the current research result and identifies `002008.SZ`, `300308.SZ`, and `002025.SZ` as the active fit pool, while broader watch expansion still fails target. This supersedes stale classifier readings from older 60m parameter artifacts, but remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading until OOS/generalization validation passes.

## D198: Corrected runner OOS still fails promotion guardrails
Status: accepted
Date: 2026-05-19

Decision:
The current 60m runner fit pool remains research-only after corrected OOS validation. Full-history performance on the active runner fit symbols is strong, but time-split and watch-symbol OOS checks fail return or sample-count guardrails. Do not promote this 60m runner to dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading. Future work should improve OOS sample coverage or add a separate robustness filter before any promotion.

## D199: One robust 60m symbol is not enough for promotion
Status: accepted
Date: 2026-05-19

Decision:
The 60m runner robustness filter may identify single-symbol opportunity candidates, but promotion requires at least three robust symbols by default. Current validation finds only `002008.SZ` robust, so the strategy remains research-only. Do not promote single-symbol robustness to dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading; use it only as a watch/research signal until broader robustness is proven.

## D200: 60m runner shape similarity alone is insufficient
Status: accepted
Date: 2026-05-19

Decision:
The project may use robust-symbol entry features as a research ranking signal, but shape similarity alone must not define the 60m execution universe. The first similarity scan around `002008.SZ` found visually/technically similar symbols, yet Top3 still missed the 60m return and win-rate guardrails and wider pools degraded. Future work should combine similarity with OOS return feedback, sector/regime confirmation, or stronger adverse-excursion filters before any promotion. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D201: OOS feedback improves 60m similarity ranking but needs combo OOS
Status: accepted
Date: 2026-05-19

Decision:
The 60m runner similarity ranker should combine entry-shape similarity with full-history and last-30% OOS feedback instead of using shape alone. The first feedback-ranked Top5 pool met in-sample 60m guardrails, while pure shape ranking failed. However, because some selected symbols are individually weak and the result is a ranked-pool validation, it must remain research-only until a separate Top5 combination OOS validation passes. Do not promote it to dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading yet.

## D202: Feedback-ranked 60m Top5 fails clean promotion checks
Status: accepted
Date: 2026-05-19

Decision:
The feedback-ranked 60m Top5 pool should remain research-only. It passes full-history validation but fails time-split OOS guardrails due to insufficient trade count and sub-target last-30% return, and its selection used OOS feedback. Future promotion requires walk-forward selection where ranking is trained before the test window, then validated on unseen forward data. Do not promote this pool to dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D203: 60m walk-forward selection is clean but still too sparse
Status: accepted
Date: 2026-05-19

Decision:
60m runner pool selection must be validated by train-before-test walk-forward logic before promotion. The first clean walk-forward run produced high forward return on the Top3 pool, but failed promotion because last-30% closed-trade count was too low. Keep this strategy research-only; do not promote it to dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading until forward sample coverage improves across multiple symbols/windows.

## D204: 60m runner fails rolling walk-forward stability
Status: accepted
Date: 2026-05-19

Decision:
The current 60m runner pool must not be promoted after rolling walk-forward validation. Single-window forward payoff exists, but four rolling train/test windows show zero passing windows and too few forward trades. Future work should change the 60m signal structure or use lower-period early detection to create more verified triggers, rather than narrowing the symbol pool further. This remains research-only and must not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D205: Lower-period triggers solve sample count but not edge yet
Status: accepted
Date: 2026-05-19

Decision:
The micro-to-macro direction should continue as research because 15m/5m lower-period triggers materially increase 60m sample count, but the current 60m confirmation and exit rules do not create enough expectancy. Do not promote the micro-trigger validator to dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading. Future work should tune 60m confirmation quality and exits for the lower-period trigger stream rather than narrowing symbols further.

## D206: 60m confirmation tuning improves micro triggers only marginally
Status: accepted
Date: 2026-05-19

Decision:
Tuning 60m confirmation after 15m lower-period triggers is directionally useful but insufficient by itself. The best short scan improved average return and kept enough trades, but win rate stayed below target and average return remains far from the 60m promotion threshold. Keep the micro-trigger strategy research-only; future work should analyze and reduce losing paths or tune exits, not only tighten 60m confirmation. Do not change dashboard defaults, daily-plan defaults, Paper execution, QMT, or live trading.

## D207: Sector 5m dual-MA tracking is cache-first and research-only
Status: accepted
Date: 2026-07-17

Decision:
The sector tracker may refresh Eastmoney industry/concept catalogs and original 5m board K-lines only through an explicit network action, then scan local cache with configurable moving-average windows such as MA77/MA99. Breakout results are research alerts only and must not create orders, alter strategy defaults, bypass risk checks, or enable QMT/live trading.

## D208: Sector prestart uses Guolian membership and confirmed stock leaders
Status: accepted
Date: 2026-07-17

Decision:
The sector tracker should read industry/concept membership from Guolian local block files, enrich member identity and quotes from Tencent, and treat a sector as prestart only while the board remains below or near MA77/MA99 and at least two member stocks have recent dual-MA breakouts, 1.5x volume, and positive relative strength. This is a research alert only and must not trigger orders or change execution defaults.

## D209: Historical sector leaders use a ten-day 5m lookback
Status: accepted
Date: 2026-07-17

Decision:
After a board has crossed MA77/MA99, historical leader attribution should inspect the 480 original 5m bars before the board breakout, identify member stocks that crossed first, and report lead bars plus stock excess return from the board breakout to the latest bar. Selected board/member caches should request at least 600 bars so MA99 warm-up does not consume the ten-day analysis window. When Tencent returns shorter member history, Sina original 5m bars may fill the cache; when Eastmoney board history is unavailable, an explicitly labeled member-equal-weight board series may be used. This remains research-only.

## D210: Active sector uses bounded live quote polling
Status: accepted
Date: 2026-07-17

Decision:
While a user keeps a selected sector page visible, the tracker may fetch that sector's Tencent member quotes in batches every five seconds and update the unfinished member-equal-weight 5m bar plus displayed member prices. The broader sector list remains cache-first and rerenders every 30 seconds; hidden pages pause live polling. This is market-data display only and must not trigger orders, change strategy defaults, bypass risk checks, or enable live trading.

## D211: Sector tracker uses 15m bars
Status: accepted
Date: 2026-07-17

Decision:
The sector tracker now uses original 15m board/member bars instead of 5m bars. MA77/MA99, 600-bar selected caches, 30-second list refresh, and five-second active-sector quote updates remain unchanged; the ten-trading-day historical-leader window becomes 160 15m bars. This supersedes the 5m period details in D207, D209, and D210 while remaining research-only.

## D212: Sector tracker universe is Guolian self-selected groups
Status: accepted
Date: 2026-07-17

Decision:
The sector tracker should show only every active user-created stock group in Guolian's local cloud-store index, rather than the full Eastmoney industry/concept catalog. Because these custom groups have no native board instrument, their 15m board series must be explicitly labeled and calculated as an equal-weight index of cached constituent bars. This remains research-only and must not trigger orders or change execution defaults.

## D213: Sector member cache supports stock drill-down
Status: accepted
Date: 2026-07-18

Decision:
When a stock is opened from the sector tracker and the general market cache has no matching minute bars, `/data/bars` may read the already verified sector-tracker member cache for that symbol and period. This avoids duplicate downloads and empty stock charts while preserving the cache-first, research-only boundary.

## D214: MA crossing direction has explicit terminology
Status: accepted
Date: 2026-07-18

Decision:
For both boards and stocks, a close crossing from not above both configured moving averages to above both is `向上突破`; a close crossing from not below both averages to below both is `跌破`. A continuing position is only `双线上` or `双线下`, never a new crossing alert. Every crossing alert must expose its 15m bar time and close price and remain research-only.

## D215: Sector tracker supports five analysis periods
Status: accepted
Date: 2026-07-18

Decision:
The Guolian watchlist tracker supports `5m`, `15m`, `30m`, `60m`, and `day` with the same configurable dual-MA crossing semantics. Each period keeps a ten-trading-day leader window (480/160/80/40/10 bars), stores its cache independently, and builds the custom-board series from equal-weight constituent bars for that period. This supersedes the single-15m restriction in D211 and the 15m-only wording in D214 while remaining research-only.

## D216: Real-time sector alerts require symmetric board context
Status: accepted
Date: 2026-07-18

Decision:
While the tracker page is open, one five-second Tencent quote pass may cover every unique stock in all active Guolian watchlist groups for the selected period. Every fresh stock dual-MA cross is retained as an alert, but it is labeled `板块趋势已确认` only when the equal-weight board moves in the same direction, is within ±1.5% of the relevant configured MA boundary, and at least 60% of scanned constituents have the same trend direction. Upward and downward rules are exact mirrors. Alerts are deduplicated locally and may use user-enabled sound/desktop notifications. Tencent polling is five-second quasi-real-time, not broker or exchange tick data, and remains research-only. This supersedes the selected-sector-only scope and hidden-page pause in D210.

## D217: Both latest crossing directions remain visible at every tracked level
Status: accepted
Date: 2026-07-18

Decision:
Board and constituent displays must retain the most recent `向上突破` and the most recent `跌破` independently instead of collapsing them into only the later direction. Stock drill-down provides one-click `5m`/`15m`/`30m`/`60m`/`day` switching and recomputes both latest crossing markers from that period's bars using the two longest configured MA windows. Sector-tracker member caches may be merged with general market caches so a stale general cache cannot hide newer tracked bars. This remains research-only.

## D218: Crossing views prioritize readable event attribution
Status: accepted
Date: 2026-07-18

Decision:
Upward-breakout and downward-breakdown data must be shown as separate direction/time/price blocks rather than compressed inline text. Chart marker labels stay short, while crosshair hover exposes the full direction, configured MA pair, event price, OHLC, and MA values. Stock pages opened from sector crossing links hide unrelated strategy markers so the two MA events remain clear. Chart input must keep only the latest bar for duplicate timestamps, and the local launcher must apply database migrations before starting the API.

## D219: MA crosses require matching trend direction
Status: accepted
Date: 2026-07-18

Decision:
An upward MA77/MA99 event requires the current close to cross above both averages on an up bar, exceed the close 20 bars earlier, both averages to rise, and the shorter configured average to be at or above the longer one. A downward event uses the exact inverse. This prevents a falling-trend rebound from being labeled an upward breakout. Hovering within eight bars of the nearest event must show that event's time, OHLC, price, and MA values.

## D220: Sector stock minute charts keep one explicit source
Status: accepted
Date: 2026-07-18

Decision:
Tracked stock minute history uses Tencent original bars whenever Tencent returns at least 100 rows, sufficient for MA99 calculation. Sina is only a zero/short-history fallback. A sector-tracker stock chart must not merge general and sector provider caches, and the active K-line source must be visible in the chart header. This supersedes the cache-merging clause in D217 and does not claim Guolian-native K-line equivalence.

## D221: Latest MA crossing is retained separately from trend confirmation
Status: accepted
Date: 2026-07-18

Decision:
The latest raw crossing above or below both configured averages is always retained with exact date, minute, and close price. A matching 20-bar price direction classifies it as confirmed `向上突破` or `向下跌破`; otherwise it is a counter-trend `向上穿越·反抽未确认` or `向下穿越·回踩未确认`. This supersedes the filtering rule in D219, which could incorrectly replace a recent event with an older one. Chart crosshair date/OHLC/change/volume/amount/MA readouts are visible by default.

## D222: Each configured MA has independent crossing events
Status: accepted
Date: 2026-07-18

Decision:
An upward or downward crossing belongs to the specific configured moving average crossed on that bar. MA77 and MA99 retain separate latest upward/downward time and close price and create separate chart markers and real-time alerts. A transition into price above or below both averages is a `双线状态` event, not evidence that both averages were crossed simultaneously; it is labeled trend-confirmed only when the 20-bar price direction agrees. This supersedes the combined-cross terminology in D214, D217, D219, and D221.

## D223: Dense MA chart markers use arrows plus hover details
Status: accepted
Date: 2026-07-18

Decision:
MA crossing markers render only their colored direction arrow on the K-line. Inline event text is omitted because nearby MA77/MA99 events overlap at intraday scales. Arrow and pinned-card colors match the corresponding MA line. The latest event card is visible by default, remains locked after the cursor leaves, and switches when the cursor moves within eight bars of another arrow; it exposes the full direction, MA window, exact date, price, OHLC, and MA values.

## D224: Near-MA warnings require active convergence
Status: accepted
Date: 2026-07-19

Decision:
Boards and stocks create a near-MA warning only when price is within ±1.5% of a configured average, the distance shrinks versus the previous bar, and price moves toward that average. A real crossing takes priority over a near warning. Each entity, period, MA, direction, and K-line time is deduplicated so five-second Tencent polling cannot repeat the same warning. These are quasi-real-time research alerts, not exchange or broker push data.

## D225: Breakout confirmation uses the trend before the crossing bar
Status: accepted
Date: 2026-07-19

Decision:
An MA crossing is confirmed from the price trend before the event, not from the crossing candle alone or the MA slope alone. For each direction, compare the average close of the first five and last five bars in the preceding 20-bar window, excluding the crossing bar, then require the crossing candle to move in the same direction. Raw counter-trend crossings remain visible as `反抽未确认` or `回踩未确认`, but cannot replace the separately retained latest confirmed breakout or breakdown. This refines D221 and D222 across stock charts, sector charts, and live alerts.

## D226: MA hover cards are transient and proximity-bound
Status: accepted
Date: 2026-07-19

Decision:
MA event detail cards appear only while the crosshair is within eight K-line bars of the nearest arrow. Moving outside that range or leaving the chart clears the card immediately, and no event card is pinned by default. This supersedes the persistent-lock behavior in D223 while retaining the same wider hover target.

## D227: Counter-trend MA crosses can earn confirmation from follow-through
Status: accepted
Date: 2026-07-19

Decision:
A counter-trend upward crossing starts as `反抽未确认` but upgrades to `反抽确认` only when the next completed K-line closes above the crossed average; a dual-line event requires that next close above both configured averages. The unfinished real-time K-line never participates in confirmation. The downward rule is symmetric. A pending rebound is marked failed only after price returns below the relevant average or both averages while the preceding price trend is again downward. The next completed K-line creates one deduplicated confirmation alert. This refines D225: pre-cross trend may confirm immediately, while post-cross follow-through may confirm a counter-trend crossing later.

## D228: MA tracking charts show only the latest signal in each direction
Status: accepted
Date: 2026-07-19

Decision:
MA tracking charts and their summary strip display only the most recent upward crossing and the most recent downward crossing for the active period. MA77 and MA99 events on the same K-line are merged into one signal labeled with both averages. Historical crossings remain available internally only to determine the latest event and confirmation state; they do not create additional chart arrows. When an explicit MA query is active, unrelated historical strategy markers are hidden.

## D229: MA tracking charts show the latest two signals in each direction
Status: accepted
Date: 2026-07-19

Decision:
MA tracking charts and summaries display the two most recent upward crossings and the two most recent downward crossings for the active period, for at most four MA arrows. MA77 and MA99 events on the same K-line count as one merged event. Older crossings remain internal only for calculation and do not render. Explicit MA tracking views continue to hide unrelated strategy markers. This supersedes the one-event limit in D228.

## D230: Bank is a fixed supplemental tracking board
Status: accepted
Date: 2026-07-19

Decision:
The tracker includes a fixed `银行` board (`GLBANK`) in addition to every Guolian self-selected board. Its constituents are the deduplicated union of the local Guolian industry groups `农商行`, `城商行`, `股份制银行`, and `国有大型银行`; it uses the same watchlist UI, multi-period caches, dual-MA tracking, and alert rules. This supplemental board does not modify the user's Guolian self-selected groups.

## D231: Confirmed 5m sector signals may drive opt-in paper orders
Status: accepted
Date: 2026-07-19

Decision:
The user-approved automatic runner may convert completed 5m constituent MA77/MA99 signals into Paper Broker orders only. An upward order requires a confirmed stock crossing plus same-direction board trend, the board within ±1.5% of the crossed average, and at least 60% same-direction member breadth; downward exits use the symmetric rule and sell only an existing paper position. At most one leading buy per board and completed bar, and at most three buys per cycle, may execute. A durable signal hash prevents duplicate execution, every order passes existing risk controls and audit logging, and the service does not process stale or non-current-day signals. The runner is disabled by default in code and enabled explicitly by environment or UI. This narrowly supersedes the no-paper-order clauses in D207, D208, D210, D212, D214, D215, and D216; sector research signals still cannot create QMT or live orders.

## D232: Automatic paper events use server-side personal-WeChat delivery
Status: accepted
Date: 2026-07-19

Decision:
When explicitly enabled, filled or rejected automatic Paper Broker orders and distinct automatic-runner errors are pushed server-side through ServerChan to the user's configured personal-WeChat channel. Skipped signals do not notify. Delivery is independent of the browser and is recorded in the audit log. The ServerChan SendKey must remain in the macOS Keychain and be loaded by the persistent launcher at runtime; it must not be committed, returned by status APIs, or written to application logs. Mobile delivery does not broaden execution beyond paper trading and still depends on the local Mac being powered, awake, and online during market hours.

## D233: Sector tracker is the primary operating workspace
Status: accepted
Date: 2026-07-19

Decision:
`/sector-tracker` is the main operating page for sector monitoring and paper automation. It keeps the watchlist, selected board or constituent K-line, all constituent states, MA warnings, paper account summary, positions, recent fills, automatic-trading state, personal-WeChat state, and manual stop in one workspace. Constituent clicks and period changes remain inside this page; the research-heavy `/trading` page stays available but is no longer the primary sector workflow.

## D234: Sector synchronization uses period-specific history budgets
Status: accepted
Date: 2026-07-20

Decision:
Sector synchronization and chart display use at most 600 bars for 5m, 480 for 15m, 360 for 30m, 300 for 60m, and 250 for day data. A custom long MA raises the limit when needed so at least 100 additional bars remain beyond the longest configured average. Desktop sector charts use 70% of viewport height with a 680px minimum and 820px maximum; mobile retains its smaller fixed height.

## D235: Sector charts open on an enlarged recent-K-line window
Status: accepted
Date: 2026-07-20

Decision:
Every 5m/15m/30m/60m/day sector or constituent chart opens on a period-aware recent window instead of fitting the full synchronized history. Desktop shows 96/80/72/64/80 bars respectively, mobile caps the initial window at 48 bars, and the full cached history remains available through horizontal drag or the explicit range controls.

## D236: Remote sector search feeds a reversible local custom catalog
Status: accepted
Date: 2026-07-20

Decision:
Sector-tracker searches may explicitly query the Eastmoney industry/concept catalog and import a selected board plus its constituents into a local custom catalog. Imported boards use Tencent live quotes and the existing cache/MA workflow. Removing an imported board only removes it from the local catalog; cached history remains and the same board can be searched and added again. Guolian self-selected groups remain read-only.

## D237: Live chart updates preserve the operator viewport
Status: accepted
Date: 2026-07-20

Decision:
Five-second live quote updates and thirty-second cache refreshes must preserve the user's current historical pan and zoom range for the active symbol and period. The chart may return to a predefined recent/all/date range only after the operator explicitly selects that range or changes the active symbol/period. Wheel and explicit `+`/`−` controls use a visibly larger zoom step so one action materially changes the K-line window.

## D238: Paper validation uses broad signal coverage with board caps
Status: accepted
Date: 2026-07-20

Decision:
Automatic 5m paper validation scans every Guolian and locally imported board and keeps every unique qualified stock signal. The account starts with 10,000,000 CNY, targets approximately 100,000 CNY per new stock, permits at most 100 active stocks globally and three active stocks attributed to one board, and does not apply the former 20%/80% paper exposure ratios. Board context uses a volatility-adaptive MA proximity threshold of `1.5% + 0.5 * ATR14%`, clamped to 1.5%-3.5%, at least 55% same-direction breadth, and recent directional consistency. Ready boards and their scanned constituents rank by visible 0-100 strength scores combining price/MA momentum, proximity to the nearest configured MA, and leadership or relative-strength activity. Closed automatic trades expose win rate, average return, and realized PnL for strategy validation. This supersedes the fixed 1.5%, 60% breadth, one-stock-per-board-bar, and three-buys-per-cycle clauses in D231.

## D239: Background refresh is non-disruptive and custom-board cache is complete
Status: accepted
Date: 2026-07-20

Decision:
Five-second quotes update client state directly, while the thirty-second server refresh runs as a low-priority transition only when the page is visible. Neither path may reset the active chart viewport. Explicit synchronization of a locally imported board requests history for all constituents up to the 200-member API limit. Beijing Exchange quotes use Tencent's `bj` prefix and minute history falls back to Sina when Tencent has no rows.

## D240: Mobile sector data is complete and MA distance is directional
Status: accepted
Date: 2026-07-20

Decision:
The dashboard declares a device-width viewport so the sector workspace uses its mobile layout instead of a desktop-sized virtual viewport. Wide constituent tables remain horizontally swipeable. Nearest-MA distance preserves its sign and is labeled as `高于MA +x%` or `低于MA -x%`; proximity thresholds are shown separately and continue to use the absolute distance.

## D241: The board rail supports direct drag-to-scroll
Status: accepted
Date: 2026-07-20

Decision:
When the compact board rail cannot display its full row width, pressing and dragging anywhere in the rail scrolls it horizontally for mouse, pointer, and touch input. Vertical scrolling remains available, a drag suppresses accidental board navigation, and a normal click still opens the selected board.

## D242: Paper buys use board lots and trade displays keep stock identity
Status: accepted
Date: 2026-07-20

Decision:
Automatic Paper buys target 100,000 CNY per new stock and round down to a 100-share A-share board lot without exceeding that amount. Position and fill displays retain both stock name and market-qualified symbol and expose cost, latest value, and PnL details. Browser sounds use separate joyful buy, subdued sell, and excited warning effects; these presentation changes do not alter Paper-only execution boundaries.

## D243: Automatic Paper exits enforce A-share T+1
Status: accepted
Date: 2026-07-20

Decision:
Automatic Paper sells may use only quantities bought before the current Shanghai trade date. Same-day buys remain held with zero available quantity and a T+1 blocked status when a sell signal arrives. A breakdown for a symbol without an active Paper position creates neither an order nor a visible automatic-sell event.

## D244: Paper trade rows retain lifecycle context and open stock charts
Status: accepted
Date: 2026-07-20

Decision:
Current positions and automatic fills expose Shanghai buy/sell timestamps, human-readable MA trigger reasons, and the originating board. Stock labels in both tables link back to the matching constituent K-line while preserving the active period and configured MA windows. Open positions keep sell time and sell reason empty until an actual sell fill exists.

## D244: Alert channels remain independently operator-controlled
Status: accepted
Date: 2026-07-20

Decision:
The sector workspace exposes independent controls for browser desktop sound alerts and ServerChan personal-WeChat reminders. Stopping either channel suppresses subsequent notifications immediately without disabling automatic Paper trading, changing trade execution, or exposing the ServerChan SendKey.

## D245: Automatic Paper trades require minimum board alignment
Status: accepted
Date: 2026-07-20

Decision:
A constituent 5m MA77/MA99 upward cross may enter the automatic Paper order path only when its board trend is upward and the board is either within its dynamic proximity threshold of the same MA or already above it. Downward exits apply the symmetric rule. Board breadth remains reference data rather than a hard execution gate. This restores minimum board context after the stock-only execution rule.

## D246: T+1 is an eligibility guard and exits use 15m breakdowns
Status: accepted
Date: 2026-07-20

Decision:
Automatic Paper entries use constituent 5m upward MA77/MA99 crosses. Reaching the next trade date never forces a sale: a position exits only after it is T+1 sellable and a new constituent 15m downward MA77/MA99 cross occurs with the board aligned downward and near or below the same MA. A 5m downward cross cannot sell. Same-day 15m exit signals remain blocked and are not carried into the next day without a new qualifying 15m cross. This supersedes the 5m-exit portions of D231, D243, and D245 while retaining T+1 settlement protection.

## D247: Automatic Paper exits remain on 5m; 15m is observation
Status: accepted
Date: 2026-07-20

Decision:
Automatic Paper entries and exits both use qualified constituent 5m MA77/MA99 crosses with matching board context. T+1 only determines whether an existing position is legally sellable: after it becomes sellable, no sale occurs until a new 5m downward cross appears. If no 5m breakdown occurs, the position remains held while 15m upward MA77/MA99 progress is observation or alert context only and creates no order. This supersedes D246.

## D248: Tencent native weekly bars are the weekly stock source
Status: accepted
Date: 2026-07-20

Decision:
Weekly constituent K-lines use Tencent's native `week` endpoint rather than resampled daily bars. The tracker retains 250 weekly bars for MA77/MA99 analysis. Board weekly history may use a native board index when available or an equal-weight synthesis of Tencent constituent weekly bars; cached constituent membership may be reused when the remote catalog is unavailable. This data-source decision does not yet change automatic Paper entry or exit rules.

## D249: Weekly pullbacks create a watch state before a 15-minute entry
Status: accepted
Date: 2026-07-20

Decision:
A weekly board setup requires its four most recent completed weekly candles to close above MA77 and MA99 while the distance to the nearer average generally contracts, followed by the current weekly candle touching the 1.5%-3.5% adaptive MA zone without materially failing below both averages. This setup creates observation only. A Paper buy becomes eligible after the board and constituent each complete an upward 15-minute MA77/MA99 cross and the following completed 15-minute candle remains above the crossed average; the constituent confirmation must occur within one hour of the board confirmation. Existing position limits, 100,000 CNY sizing, Paper-only execution, 5m exits, and T+1 settlement remain unchanged.

## D250: Weekly pullback entries are leader-first
Status: accepted
Date: 2026-07-21

Decision:
After D249's weekly pullback setup, the 15-minute board is context rather than a breakout trigger: it must be below MA77 or MA99, within its 1.5%-3.5% adaptive near zone, and actively approaching the line. A constituent may buy when its own upward 15-minute MA77/MA99 cross is retained by the next completed candle; execution does not wait for the board to cross. Candidates are ordered by confirmation time and strength under the existing per-board position cap. This supersedes D249's requirement for a confirmed 15-minute board cross while preserving its weekly setup and all risk constraints.

## D251: Strong continuation replaces the broad 5-minute entry
Status: accepted
Date: 2026-07-21

Decision:
The second Paper entry captures continuation rather than a bottoming rebound. At least one completed higher timeframe, 30m or 60m, must have both the board and constituent above MA77 and MA99. The constituent must then recross MA77 or MA99 upward on 5m and remain above the crossed line on the next completed 5m candle. Its confirmed distance from that average may not exceed the board's 1.5%-3.5% adaptive threshold. The previous unclassified raw 5m breakout entry is disabled. Existing T+1 settlement and 5m breakdown exits remain unchanged.

## D252: Each board may hold six Paper stocks
Status: accepted
Date: 2026-07-21

Decision:
Automatic Paper trading may hold at most six active stocks attributed to the same board. The global cap remains 100 active positions and each new stock remains sized near 100,000 CNY.
## D253: Sector synchronization runs as an incremental background job
Status: accepted
Date: 2026-07-21

Decision:
Explicit sector synchronization returns a background job identifier immediately. Constituent and board cache files are atomically replaced as each unit completes, while the sector workspace polls progress and refreshes newly available cache data without waiting for the full universe. Network access remains explicit and dashboard reads remain cache-first.

## D254: Strong continuation entries are leader-ranked under 15m/30m alignment
Status: accepted
Date: 2026-07-21

Decision:
The second Paper entry requires the constituent's latest completed 15m and 30m candles to remain above MA77 and MA99. A completed 5m pullback recross and the following completed 5m hold remain the execution trigger. Eligible stocks are ranked within each board by a 100-point leader score: prior 15m lead 25, post-breakout board-relative return 30, breakout volume 20, pullback quality 15, and current board-relative strength 10. Completed 60m alignment is reference data only. The score controls priority under the six-stock board cap but does not replace the price trigger. This supersedes D251's 30m-or-60m board-and-stock hard gate.

## D255: Automatic Paper entries exclude ST stocks
Status: accepted
Date: 2026-07-21

Decision:
All automatic Paper buy paths reject stock names prefixed with ST, *ST, or S*ST before candidate ranking and again before execution. Existing positions remain governed by the normal T+1 and 5m breakdown exit rules; the restriction does not block legal exits.

## D256: Majority-below breadth vetoes strong-continuation entries
Status: accepted
Date: 2026-07-21

Decision:
Before the second Paper entry is ranked, the system separately measures the percentage of constituents whose latest completed candle is below both MA77 and MA99 on 15m and 30m. If either percentage is at least 50%, every strong-continuation buy for that board is vetoed. Both percentages must be available and below 50% before a constituent's 5m confirmation and leader score may proceed. This is a downside veto, not a requirement that a majority of constituents already be above both averages.

## D257: Strong-continuation entries use three 5m triggers
Status: accepted
Date: 2026-07-21

Decision:
The second Paper entry accepts three completed-5m triggers: a confirmed MA77/99 reclaim, a restart after holding both averages on a shallow retest, or an opening-volume continuation that closes through the first 5m candle high by 10:00. Every trigger still requires completed 15m and 30m candles above both averages, board downside breadth below 50% on both periods, leader score at least 45, and current daily strength within the board's top 20%. Trigger priority is opening continuation, retest restart, then MA reclaim. Existing ST exclusion, six-stock board cap, T+1, and 5m breakdown exits remain unchanged.
## D258: Tencent quotes use one adaptive shared poller
Status: accepted
Date: 2026-07-21

Decision:
Tencent quote requests are owned by one server-side cache instead of individual browser or Paper-runner requests. The active board and held Paper symbols use a three-second target cycle, while the remaining tracked universe rotates over ten seconds in batches of at most 80 symbols. Focus symbols are excluded from background batches. Failures back off through 5/10/20/30 seconds with jitter, and off-market polling slows to 30/60-second cycles. Consumers read the shared snapshot and remain cache-first while the first quote batch is loading.

## D259: Strategy-near and Paper fills use local natural voice alerts
Status: accepted
Date: 2026-07-21

Decision:
The automatic buy/sell warning panel may add research-only `near` alerts before the two existing Paper entry strategies confirm. A weekly-pullback prealert requires the existing weekly setup, an approaching 15-minute board, and an approaching constituent; a continuation prealert requires completed 15m/30m dual-MA alignment, both breadth vetoes passing, top-20% live strength, leader score at least 45, and an approaching 5-minute trigger. These near alerts never enter the order path. Browser voice uses local MLX-Audio with the standard-Mandarin Kokoro voice. Near alerts speak board, leader stock, period, and remaining strategy distance; filled Paper trades speak board, stock, side, price, and fill time. Rejected or skipped orders do not receive buy/sell voice wording, and the operator's desktop alert switch stops both tones and voice.

## D260: Paper exits require a completed 5m close below both long averages
Status: accepted
Date: 2026-07-21

Decision:
An automatic Paper sell is eligible only when a constituent's latest completed 5-minute candle newly closes below both MA77 and MA99. A live unfinished candle, a close below only one average, or board context alone cannot sell. The stock must still have a Paper position and T+1 sellable quantity. This supersedes D245 and D247 for exit confirmation and board-context requirements; entry rules remain unchanged.

## D261: Paper exits use the completed dual-MA state, not only the crossing event
Status: accepted
Date: 2026-07-21

Decision:
An existing Paper position becomes sell-eligible whenever the latest completed 5-minute candle closes below both MA77 and MA99, even if the initial downward crossing occurred on an earlier candle or while T+1 blocked the sale. Each completed candle has its own deduplicated signal time. Unfinished candles, single-average failures, positions without T+1 sellable quantity, and stocks without positions still cannot sell. This supersedes D260's new-cross requirement.

## D262: Paper exits require completed 5m and 15m dual-MA agreement
Status: accepted
Date: 2026-07-21

Decision:
An existing Paper position becomes sell-eligible only when both the latest completed 5-minute candle and the latest completed 15-minute candle close below MA77 and MA99. The sell uses the latest completed 5-minute signal time and still requires T+1 sellable quantity. A failure on only one period or one average cannot sell. This supersedes D261's 5-minute-only exit state.

## D263: Dual-MA exit state carries across trade dates
Status: accepted
Date: 2026-07-21

Decision:
When completed 5-minute and 15-minute states remain below MA77 and MA99 across a trade-date boundary, an existing Paper position receives one new exit evaluation for the current trade date even if the underlying completed-bar timestamps are older. Both live period states must also remain below both averages, execution uses the current live price, and T+1 remains mandatory. State exits are deduplicated by evaluation trade date so a same-day blocked signal is not retried every poll but can be reconsidered on the next trade date.

## D264: Automatic Paper review uses the immutable fill history
Status: accepted
Date: 2026-07-21

Decision:
Automatic Paper trade review is derived from all persisted fills using FIFO buy/sell matching. Closed rows retain matched quantity, entry and exit metadata, holding time, realized P&L, and return rate; unsold quantities remain as open rows. Performance metrics and the dashboard must use the same journal so historical fills are never hidden by a recent-row display limit or overwritten by current positions.

## D265: Paper dashboard separates positions from chronological fills
Status: accepted
Date: 2026-07-21

Decision:
The Paper dashboard shows current holdings in the left table and immutable automatic fill events in the right table. Every buy and sell fill is a separate row ordered newest first; sell rows expose FIFO realized P&L and return rate. The paired trade journal remains available for later entry/exit review but does not replace the chronological transaction ledger. This supersedes D264 only for the dashboard presentation; fill retention and FIFO review rules remain unchanged.

## D266: Yake emotion analysis remains research-only
Status: accepted
Date: 2026-07-21

Decision:
Emotion and Fibonacci analysis is initially enabled only for Yake Technology (`002409.SZ`). It may display panic/euphoria scores, multi-period support and rebound levels, and 5m/15m observation states, but it must not create or modify automatic Paper orders. The client refreshes the pilot snapshot every five seconds from the shared quote cache.

## D267: Emotion analysis is available on demand for every selected stock
Status: accepted
Date: 2026-07-21

Decision:
Every valid A-share stock opened from the sector workspace may display the same research-only emotion and Fibonacci analysis. The server calculates only the currently selected stock and focuses that symbol in the shared quote cache; it must not batch-poll or batch-calculate the entire stock universe. Missing period caches produce a sync prompt, and the analysis remains isolated from automatic Paper order creation and exit rules. This supersedes D266's Yake-only scope.

## D268: Live workspace snapshots calculate only the selected board
Status: accepted
Date: 2026-07-21

Decision:
The browser live endpoint calculates only the currently selected board from the shared Tencent quote cache, so its three-second refresh does not rescan every tracked board and stock. Automatic Paper trading keeps the separate full-universe multi-period background scan. The response retains the existing snapshot fields while reporting one tracked group and selected-board member counts.

## D269: Five-minute reclaim confirmation varies by trading session
Status: accepted
Date: 2026-07-22

Decision:
The higher-timeframe continuation strategy keeps its fixed CNY 100,000 order amount. A 5-minute MA reclaim at or before 10:30 must remain confirmed for two following completed 5-minute candles; during the normal session it keeps one following confirmation candle; from 14:30 to before 14:50 the completed reclaim candle may confirm immediately because the full trading day provides context. No 5-minute continuation entry may open at or after 14:50. The completed 15m/30m alignment, board breadth, top-20% strength, leader score, ST exclusion, T+1, and exit rules remain unchanged.

## D270: Board scan requests reuse a short-lived result
Status: accepted
Date: 2026-07-23

Decision:
Identical board scan requests reuse a process-local result for 15 seconds and coalesce concurrent computation. This prevents repeated page loads from independently recalculating every tracked board and constituent. A completed market-data refresh clears the cache immediately; live selected-board snapshots and automatic Paper monitoring remain separate and continue at their existing frequencies.

## D271: Board scan cache persists until market-data refresh
Status: accepted
Date: 2026-07-23

Decision:
Board scan results persist locally by period, MA parameters, catalog paths, and query so page loads remain fast across API reloads. The first uncached request may wait up to 15 seconds for calculation; subsequent requests read the persisted result immediately. A completed market-data refresh deletes both memory and disk scan caches. This supersedes D270's 15-second expiration while retaining request coalescing and separation from live selected-board snapshots and automatic Paper monitoring.

## D272: Manual board sync defaults to the selected period
Status: accepted
Date: 2026-07-23

Decision:
The board workspace primary sync action refreshes only the currently selected period. Full six-period synchronization remains available as a secondary maintenance action so routine page use does not start a long-running all-period refresh.

## D273: Full-period board refresh runs on a market-hours scheduler
Status: accepted
Date: 2026-07-29

Decision:
The sector tracker may run a separate market-hours scheduler that refreshes all supported periods on a fixed interval. It must reuse the existing refresh pipeline, serialize against manual refresh jobs, and stay off outside trading hours. Manual current-period sync remains available for ad-hoc refreshes and troubleshooting.
