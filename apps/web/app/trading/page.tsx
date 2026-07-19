import { BottomTerminalTabs } from "../components/BottomTerminalTabs";
import { CacheWarmAction, LiveQuoteAction } from "../components/CacheStatusPanel";
import { ExecutionRailTabs } from "../components/ExecutionRailTabs";
import { KlineControls } from "../components/KlineControls";
import { MarketMonitor } from "../components/MarketMonitor";
import { PaperAutoControl } from "../components/PaperAutoControl";
import { RunSampleButton } from "../components/RunSampleButton";
import { SymbolSearchForm } from "../components/SymbolSearchForm";
import { TradingChart } from "../components/TradingChart";
import { BUY_CHASE_RISK_PCT, computeSuggestedBuySizing } from "../tradingPolicy";

type RiskStatus = {
  trading_mode: string;
  live_trading_enabled: boolean;
  manual_stop: boolean;
  max_order_quantity: number;
  max_single_position_ratio: number;
  max_total_position_ratio: number;
  daily_loss_limit: number;
};

type Account = {
  cash: number;
  market_value: number;
  total_assets: number;
  unrealized_pnl: number;
};

type Position = {
  symbol: string;
  name: string;
  quantity: number;
  available_quantity: number;
  avg_cost: number;
  latest_price: number;
  market_value: number;
  unrealized_pnl: number;
  pnl_rate: number;
};

type Order = {
  id: number;
  symbol: string;
  side: string;
  quantity: number;
  price: number | null;
  status: string;
  source: string;
  reason: string | null;
};

type Fill = {
  id: number;
  order_id: number | null;
  symbol: string;
  side: string;
  quantity: number;
  price: number;
  amount: number;
  created_at: string | null;
};

type TimelineEvent = {
  id: string;
  type: "signal" | "risk" | "order" | "fill" | "audit" | string;
  title: string;
  detail: string | null;
  status: string;
  created_at: string | null;
};

type PaperReport = {
  summary: {
    run_count: number;
    passed: number;
    failed: number;
    latest_evaluation: string;
  };
};

type PaperRun = {
  id: number;
  strategy: string;
  symbol: string;
  return_rate: number;
  filled_order_count: number;
  rejected_order_count: number;
  evaluation_status: string;
};

type Bar = {
  symbol: string;
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  amount?: number | null;
  source?: string;
};

type DataSymbol = {
  symbol: string;
  name: string;
  source: string;
  leader?: boolean;
  quote?: {
    latest: number | null;
    change_pct: number | null;
    volume: number | null;
    source: string;
  };
};

type MarketMonitorGroup = {
  id: string;
  name: string;
  mode: string;
  code?: string;
  description?: string;
  symbols: DataSymbol[];
};

type DataStatus = {
  provider: string;
  path: string;
  live: boolean;
  real_market_enabled: boolean;
  akshare_enabled: boolean;
  akshare_installed: boolean;
  ready_for_real_market: boolean;
  tushare_enabled: boolean;
  tushare_token_set: boolean;
  market_data_live_quote_enabled?: boolean;
  market_data_live_quote_timeout?: number;
};

type DataProviderOption = {
  id: string;
  name: string;
  role: string;
  stability: string;
  priority: number;
  realtime_fit: string;
  active: boolean;
  enabled: boolean;
  configured: boolean;
  note: string;
};

type DataQuality = {
  severity: "ok" | "warning" | "danger" | string;
  source: string;
  rows: number;
  first_date: string | null;
  latest_date: string | null;
  issues: { level: string; code: string; message: string }[];
};

type StrategySignal = {
  symbol: string;
  time: string;
  side: "buy" | "sell";
  price: number;
  quantity: number;
  reason: string;
  strategy: string;
  quality_score?: number;
  quality_label?: string;
  execution_status?: "pending" | "executed" | "risk_rejected" | string;
  order_id?: number | null;
};

type PeriodSignalSummary = {
  period: string;
  label: string;
  signals: StrategySignal[];
  performance: SignalPerformance;
};

type SignalPerformance = {
  closed_trades: number;
  open_trades: number;
  ignored_sells: number;
  win_rate: number;
  average_return: number;
  profit_factor: number;
  max_drawdown: number;
  average_holding_signals: number;
  average_holding_days?: number;
  equity_curve: EquityPoint[];
  trades: SignalTrade[];
};

type EquityPoint = {
  time: string;
  equity: number;
  drawdown: number;
  return_rate: number;
};

type SignalTrade = {
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  return_rate: number;
  holding_signals: number;
  holding_days?: number;
  entry_reason: string;
  exit_reason: string;
};

type MainWaveOptimizationRow = {
  breakout_lookback: number;
  volume_multiplier: number;
  exit_mode: string;
  stop_loss_pct: number;
  signal_count: number;
  closed_trades: number;
  eligible: boolean;
  candidate: boolean;
  win_rate: number;
  average_return: number;
  profit_factor: number;
  max_drawdown: number;
  score: number;
};

type MainWaveOptimization = {
  min_closed_trades: number;
  rows: MainWaveOptimizationRow[];
  best: MainWaveOptimizationRow | null;
  recommended: MainWaveOptimizationRow | null;
};

type MainWaveScan = {
  candidates: MainWaveScanRow[];
};

type MainWaveScanRow = MainWaveOptimizationRow & {
  symbol: string;
  name: string;
  sector_id: string;
  sector_name: string;
  sector_code: string;
  period: string;
  research_score?: number;
  rating?: string;
  components?: ResearchScore["components"];
  news_count?: number;
  notice_count?: number;
  sort_reason: string;
};

type ShortSwingScan = {
  candidates: ShortSwingScanRow[];
};

type ShortSwingScanRow = {
  symbol: string;
  name: string;
  period: string;
  sector_code: string;
  sector_name: string;
  signal_time: string;
  signal_price: number;
  quality_score: number;
  quality_label: string;
  research_score: number;
  rating: string;
  components: ResearchScore["components"];
  news_count: number;
  notice_count: number;
  average_return: number;
  max_drawdown: number;
  sort_reason: string;
};

type MainWaveStrategyParams = {
  breakout_lookback: number;
  volume_multiplier: number;
  exit_mode: string;
  stop_loss_pct: number;
};

type ResearchScore = {
  symbol: string;
  name: string;
  period: string;
  sector_code: string;
  sector_name: string;
  strategy: string;
  research_only: boolean;
  research_enabled?: boolean;
  research_fetch_enabled?: boolean;
  final_score: number;
  rating: string;
  components: {
    tech: number;
    sector: number;
    news: number;
    notice: number;
    value: number;
    risk: number;
  };
  data_status: Record<string, string>;
  explain: string[];
  research_events: ResearchEvent[];
};

type ResearchEvent = {
  symbol: string;
  type: string;
  source: string;
  title: string;
  summary: string;
  published_at: string;
  sentiment: number;
  impact: number;
};

type ResearchEventDelta = ResearchEvent & {
  impact_share: number;
  component_score_delta: number;
  final_score_delta: number;
};

type ResearchEventScoreGroup = {
  count: number;
  component_weight: number;
  weighted_sentiment: number | null;
  component_score: number;
  final_score_contribution: number;
  event_deltas: ResearchEventDelta[];
};

type ResearchEventScoreTrace = {
  symbol: string;
  source: string;
  research_only: boolean;
  model: string;
  news: ResearchEventScoreGroup;
  notice: ResearchEventScoreGroup;
};

type QmtStatus = {
  enabled: boolean;
  configured: boolean;
  account_id_set: boolean;
  client_path_set: boolean;
  live_trading_enabled: boolean;
  market_data: {
    enabled: boolean;
    configured: boolean;
    connected: boolean;
    status: string;
  };
  environment: Record<string, string>;
};

type QmtChecklistItem = {
  key: string;
  label: string;
  ready: boolean;
  detail: string;
};

type BuyChecklist = {
  signalTime: string;
  signalPrice: number;
  latestPrice: number;
  deviation: number;
  chaseRisk: boolean;
  suggestedAmount: number;
  suggestedQuantity: number;
  holdingQuantity: number;
  holdingValue: number;
} | null;

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";
const signalPeriods = ["15m", "30m", "60m", "day"] as const;
const signalPeriodSet = new Set<string>(signalPeriods);
const emptySignalPerformance: SignalPerformance = {
  closed_trades: 0,
  open_trades: 0,
  ignored_sells: 0,
  win_rate: 0,
  average_return: 0,
  profit_factor: 0,
  max_drawdown: 0,
  average_holding_signals: 0,
  average_holding_days: 0,
  equity_curve: [],
  trades: [],
};
const emptyResearchScore: ResearchScore = {
  symbol: "",
  name: "",
  period: "day",
  sector_code: "",
  sector_name: "",
  strategy: "main_wave_trend_v2",
  research_only: true,
  final_score: 0,
  rating: "中性",
  components: { tech: 0, sector: 0, news: 0, notice: 0, value: 0, risk: 0 },
  data_status: {},
  explain: [],
  research_events: [],
};
const emptyResearchEventScoreTrace: ResearchEventScoreTrace = {
  symbol: "",
  source: "empty",
  research_only: true,
  model: "deterministic_sentiment_impact_v1",
  news: { count: 0, component_weight: 0.1, weighted_sentiment: null, component_score: 50, final_score_contribution: 5, event_deltas: [] },
  notice: { count: 0, component_weight: 0.15, weighted_sentiment: null, component_score: 50, final_score_contribution: 7.5, event_deltas: [] },
};

type TradingPageProps = {
  searchParams?: Promise<{ symbol?: string; name?: string; period?: string; ma?: string; indicators?: string; strategy?: string; breakout_lookback?: string; volume_multiplier?: string; exit_mode?: string; stop_loss_pct?: string; detail?: string; sector?: string; market_sort?: string; core?: string; scan?: string; focus?: string; cross_direction?: string; cross_at?: string; cross_price?: string }>;
};

async function fetchJson<T>(path: string, fallback: T, timeoutMs = 800): Promise<T> {
  try {
    const response = await fetch(`${apiBase}${path}`, { cache: "no-store", signal: AbortSignal.timeout(timeoutMs) });
    if (!response.ok) return fallback;
    return (await response.json()) as T;
  } catch {
    return fallback;
  }
}

function money(value: number): string {
  return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function signedPercent(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function compactNumber(value: number): string {
  if (value >= 100000000) return `${(value / 100000000).toFixed(2)}亿`;
  if (value >= 10000) return `${(value / 10000).toFixed(2)}万`;
  return value.toLocaleString("zh-CN");
}

function normalizeSymbol(value: string | undefined): string | undefined {
  const text = value?.trim().toUpperCase();
  if (!text) return undefined;
  if (text.includes(".")) return text;
  if (/^[69]/.test(text)) return `${text}.SH`;
  return `${text}.SZ`;
}

function strategyMarkerPrefix(strategy: string): string {
  if (strategy === "short_quick_v1") return "短快";
  if (strategy === "short_swing_1_2d") return "短";
  return "策";
}

export default async function TradingPage({ searchParams }: TradingPageProps) {
  const params = await searchParams;
  const [risk, account, positions, closedPositions, orders, fills, timeline, report, runs, symbols, marketMonitor, dataStatus, providers, qmt, qmtChecklist] = await Promise.all([
    fetchJson<RiskStatus>("/risk/status", {
      trading_mode: "paper",
      live_trading_enabled: false,
      manual_stop: false,
      max_order_quantity: 0,
      max_single_position_ratio: 0,
      max_total_position_ratio: 0,
      daily_loss_limit: 0,
    }),
    fetchJson<Account>("/paper/account", { cash: 100000, market_value: 0, total_assets: 100000, unrealized_pnl: 0 }),
    fetchJson<Position[]>("/paper/positions", []),
    fetchJson<Position[]>("/paper/closed-positions", []),
    fetchJson<Order[]>("/paper/orders", []),
    fetchJson<Fill[]>("/paper/fills", []),
    fetchJson<TimelineEvent[]>("/paper/timeline?limit=18", []),
    fetchJson<PaperReport>("/paper/report", {
      summary: { run_count: 0, passed: 0, failed: 0, latest_evaluation: "none" },
    }),
    fetchJson<PaperRun[]>("/paper/runs", []),
    fetchJson<DataSymbol[]>("/data/symbols", []),
    fetchJson<MarketMonitorGroup[]>("/data/market-monitor", []),
    fetchJson<DataStatus>("/data/status", {
      provider: "csv",
      path: "data/sample",
      live: false,
      real_market_enabled: false,
      akshare_enabled: false,
      akshare_installed: false,
      ready_for_real_market: false,
      tushare_enabled: false,
      tushare_token_set: false,
      market_data_live_quote_enabled: false,
      market_data_live_quote_timeout: 2,
    }),
    fetchJson<DataProviderOption[]>("/data/providers", []),
    fetchJson<QmtStatus>("/qmt/status", {
      enabled: false,
      configured: false,
      account_id_set: false,
      client_path_set: false,
      live_trading_enabled: false,
      market_data: { enabled: false, configured: false, connected: false, status: "disabled" },
      environment: {},
    }),
    fetchJson<QmtChecklistItem[]>("/qmt/checklist", []),
  ]);
  const latestRun = runs[0];
  const activeSymbol = normalizeSymbol(params?.symbol ?? latestRun?.symbol ?? positions[0]?.symbol) ?? "000001.SZ";
  const activeName = params?.name?.trim() || symbolName(activeSymbol, symbols, positions);
  const activePeriod = normalizePeriod(params?.period);
  const activeStrategy = normalizeStrategy(params?.strategy);
  const focusBuy = params?.focus === "buy";
  const activeMainWave = isMainWaveStrategy(activeStrategy);
  const strategyParams = normalizeMainWaveParams(params);
  const strategyQuery = strategyParamQuery(activeStrategy, strategyParams);
  const maWindows = normalizeMa(params?.ma);
  const maQuery = maWindows.join(",");
  const indicators = normalizeIndicators(params?.indicators);
  const barLimit = historyLimit(activePeriod);
  const signalsEnabledForPeriod = signalPeriodSet.has(activePeriod);
  const [bars, strategySignals, alternateMainWaveSignals, alternateReboundSignals, signalPerformance, researchScore, researchEventScoreTrace] = await Promise.all([
    fetchJson<Bar[]>(`/data/bars?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}`, [], 2500),
    signalsEnabledForPeriod ? fetchJson<StrategySignal[]>(
      `/signals/status?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}&strategy=${activeStrategy}${strategyQuery}`,
      [],
      1000,
    ) : Promise.resolve([]),
    activeMainWave
      ? Promise.resolve([])
      : signalsEnabledForPeriod ? fetchJson<StrategySignal[]>(
        `/signals/status?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}&strategy=main_wave_trend_v2`,
        [],
        1000,
      ) : Promise.resolve([]),
    activeStrategy === "ma_reversion_w_macd"
      ? Promise.resolve([])
      : signalsEnabledForPeriod ? fetchJson<StrategySignal[]>(
        `/signals/status?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}&strategy=ma_reversion_w_macd`,
        [],
        1000,
      ) : Promise.resolve([]),
    signalsEnabledForPeriod ? fetchJson<SignalPerformance>(
      `/signals/performance?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}&strategy=${activeStrategy}${strategyQuery}`,
      emptySignalPerformance,
      1000,
    ) : Promise.resolve(emptySignalPerformance),
    fetchJson<ResearchScore>(
      `/research/score?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}&strategy=${activeStrategy}${strategyQuery}`,
      { ...emptyResearchScore, symbol: activeSymbol, name: activeName, period: activePeriod, strategy: activeStrategy },
      800,
    ),
    fetchJson<ResearchEventScoreTrace>(
      `/research/event-score-trace?symbol=${activeSymbol}&limit=80`,
      { ...emptyResearchEventScoreTrace, symbol: activeSymbol },
      500,
    ),
  ]);
  const mainWaveSignals = activeMainWave ? strategySignals : alternateMainWaveSignals;
  const reboundSignals = activeStrategy === "ma_reversion_w_macd" ? strategySignals : alternateReboundSignals;
  const multiPeriodSignals: PeriodSignalSummary[] = await Promise.all(signalPeriods.map(async (period) => {
    const limit = historyLimit(period);
    let signals = strategySignals;
    let performance = signalPerformance;
    if (period !== activePeriod) {
      [signals, performance] = await Promise.all([
        fetchJson<StrategySignal[]>(`/signals/status?symbol=${activeSymbol}&period=${period}&limit=${limit}&strategy=${activeStrategy}${strategyQuery}`, [], 500),
        fetchJson<SignalPerformance>(`/signals/performance?symbol=${activeSymbol}&period=${period}&limit=${limit}&strategy=${activeStrategy}${strategyQuery}`, emptySignalPerformance, 500),
      ]);
    }
    return {
      period,
      label: periodLabel(period),
      signals,
      performance,
    };
  }));
  const mainWaveOptimization = { min_closed_trades: 10, rows: [], best: null, recommended: null };
  const scanEnabled = params?.scan === "1";
  const mainWaveScan = { candidates: [] };
  const shortSwingScan = activeStrategy === "short_swing_1_2d" && scanEnabled
    ? await fetchJson<ShortSwingScan>(`/research/short-swing/scan?limit=${Math.min(barLimit, 5000)}&max_symbols=8`, { candidates: [] }, 500)
    : { candidates: [] };
  const latestBar = bars.at(-1);
  const previousBar = bars.at(-2);
  const referencePrice = latestBar?.close ?? fills[0]?.price ?? positions[0]?.avg_cost ?? 12;
  const quoteChange = previousBar ? (referencePrice - previousBar.close) / previousBar.close : latestRun?.return_rate ?? 0;
  const quoteDelta = previousBar ? referencePrice - previousBar.close : 0;
  const dayHigh = latestBar?.high ?? referencePrice;
  const dayLow = latestBar?.low ?? referencePrice;
  const dayOpen = latestBar?.open ?? referencePrice;
  const dayVolume = latestBar?.volume ?? 0;
  const previousClose = previousBar?.close ?? referencePrice;
  const quoteAmount = latestBar?.amount ?? referencePrice * dayVolume;
  const quoteAmountLabel = latestBar?.amount === null || latestBar?.amount === undefined ? "成交额估" : "成交额";
  const barSource = marketDataSourceLabel(latestBar?.source ?? dataStatus.provider);
  const sectorContext = findSectorContext(marketMonitor, activeSymbol, params?.sector);
  const activePosition = positions.find((row) => row.symbol === activeSymbol);
  const buySignalCount = mainWaveSignals.filter((signal) => signal.side === "buy").length;
  const sellSignalCount = mainWaveSignals.filter((signal) => signal.side === "sell").length;
  const reboundBuyCount = reboundSignals.filter((signal) => signal.side === "buy").length;
  const reboundSellCount = reboundSignals.filter((signal) => signal.side === "sell").length;
  const focusedBuySignal = [...strategySignals].reverse().find((signal) => signal.side === "buy");
  const buyChecklist = buildBuyChecklist(focusedBuySignal, referencePrice, account, risk, activePosition);
  const recentMaCrosses = recentDualMaCrosses(bars, maWindows);
  const recentUpMaCrosses = recentMaCrosses.recentUpCrosses;
  const recentDownMaCrosses = recentMaCrosses.recentDownCrosses;
  const maCrossMarkers = [
    ...recentUpMaCrosses.map((cross, index) => ({
      time: cross.point.time,
      side: "buy" as const,
      kind: "ma_cross" as const,
      maWindow: cross.windows.length === 1 ? cross.windows[0] : undefined,
      text: `向上${index + 1}`,
      detail: `${upCrossLabel(cross.point.confirmation)} MA${cross.windows.join("/")} · 价格 ${money(cross.point.price)}`,
    })),
    ...recentDownMaCrosses.map((cross, index) => ({
      time: cross.point.time,
      side: "sell" as const,
      kind: "ma_cross" as const,
      maWindow: cross.windows.length === 1 ? cross.windows[0] : undefined,
      text: `向下${index + 1}`,
      detail: `${downCrossLabel(cross.point.confirmation)} MA${cross.windows.join("/")} · 价格 ${money(cross.point.price)}`,
    })),
  ];
  const strategyChartMarkers = [
    ...(!activeMainWave && activeStrategy !== "ma_reversion_w_macd" ? strategySignals.map((signal) => ({
      time: signal.time,
      side: signal.side,
      kind: "active" as const,
      text: `${focusBuy && focusedBuySignal && signal.time === focusedBuySignal.time && signal.side === "buy" ? "聚焦" : strategyMarkerPrefix(activeStrategy)}${signal.side === "buy" ? (signal.quality_label ?? "买") : "卖"} ${money(signal.price)}`,
    })) : []),
    ...mainWaveSignals.map((signal) => ({
      time: signal.time,
      side: signal.side,
      kind: "main_wave" as const,
      text: `主${signal.side === "buy" ? (signal.quality_label ?? "买") : "卖"} ${money(signal.price)}`,
    })),
    ...reboundSignals.map((signal) => ({
      time: signal.time,
      side: signal.side,
      kind: "rebound" as const,
      text: `反${signal.side === "buy" ? "买" : "卖"} ${money(signal.price)}`,
    })),
  ];
  const signalMarkers = [
    ...maCrossMarkers,
    ...(params?.ma || params?.cross_direction ? [] : strategyChartMarkers),
  ].sort((left, right) => left.time.localeCompare(right.time));
  const bidAskRows = [
    ["卖五", referencePrice + 0.05, 1200],
    ["卖四", referencePrice + 0.04, 900],
    ["卖三", referencePrice + 0.03, 700],
    ["卖二", referencePrice + 0.02, 500],
    ["卖一", referencePrice + 0.01, 300],
    ["买一", referencePrice - 0.01, 400],
    ["买二", referencePrice - 0.02, 650],
    ["买三", referencePrice - 0.03, 850],
    ["买四", referencePrice - 0.04, 1100],
    ["买五", referencePrice - 0.05, 1300],
  ] as const;

  return (
    <main className="terminalShell">
      <section className="terminalTopbar">
        <div>
          <p className="terminalEyebrow">A-SHARE PAPER DESK</p>
          <h1>虚拟交易盘</h1>
        </div>
        <div className="modeStack">
          <span className={dataStatus.ready_for_real_market ? "statusPill safe" : "statusPill muted"}>
            {dataStatus.ready_for_real_market ? "REAL MARKET" : "LOCAL DATA"}
          </span>
          <span className="statusPill muted">非实时 / 非Level2</span>
          <span className="statusPill muted">API {apiBase.replace("http://", "")}</span>
          <a className="statusPill action" href="/sector-tracker">板块15分钟</a>
          <a className="statusPill action" href={`/strategy-compare?symbol=${activeSymbol}&period=${activePeriod}`}>策略对比</a>
          <span className={risk.manual_stop ? "statusPill danger" : "statusPill safe"}>
            {risk.manual_stop ? "手动停止 ON" : "模拟交易 ON"}
          </span>
          <span className="statusPill muted">实盘 OFF</span>
        </div>
      </section>

      <PaperAutoControl />

      <section className="accountStrip proAccountStrip">
        <article><span>总资产</span><strong>{money(account.total_assets)}</strong></article>
        <article><span>可用</span><strong>{money(account.cash)}</strong></article>
        <article><span>持仓市值</span><strong>{money(account.market_value)}</strong></article>
        <article><span>浮动盈亏</span><strong className={account.unrealized_pnl >= 0 ? "upText" : "downText"}>{money(account.unrealized_pnl)}</strong></article>
        <article className="providerSummary">
          <span>行情源</span>
          <strong>{dataStatus.provider}</strong>
          <small>{providerRecommendation(dataStatus.provider, providers)}</small>
        </article>
        <article><span>当日高低</span><strong>{money(dayHigh)} / {money(dayLow)}</strong></article>
      </section>

      <section className="proDeskGrid">
        <aside className="terminalPanel marketRail">
          <div className="panelTitle">
            <h2>市场监控</h2>
          </div>
          <SymbolSearchForm symbol={activeSymbol} />
          <MarketMonitor activeSymbol={activeSymbol} focusSymbols={symbols} groups={marketMonitor} provider={dataStatus.provider} />
        </aside>

        <section className={focusBuy ? "terminalPanel chartDeck chartDeckFocusedBuy" : "terminalPanel chartDeck"}>
          <div className="panelTitle">
            <h2>K线 / 策略监控</h2>
            <span>{activeSymbol} {activeName}</span>
          </div>
          {sectorContext && (
            <SectorContextPanel
              activeSymbol={activeSymbol}
              context={sectorContext}
              indicators={indicators}
              maQuery={maQuery}
              marketSort={params?.market_sort}
              period={activePeriod}
              strategy={activeStrategy}
              coreOnly={params?.core === "1"}
            />
          )}
          <div className="tickerTape">
            <strong>{activeSymbol}</strong>
            <span>{activeName}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{money(referencePrice)}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{quoteDelta >= 0 ? "+" : ""}{money(quoteDelta)}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{signedPercent(quoteChange)}</span>
            <span>{dataStatus.provider.toUpperCase()}</span>
            <LiveQuoteAction activeSymbol={activeSymbol} provider={dataStatus.provider} />
          </div>
          <div className="quoteBoard">
            <QuoteCell label="今开" value={money(dayOpen)} className={dayOpen >= previousClose ? "upText" : "downText"} />
            <QuoteCell label="昨收" value={money(previousClose)} />
            <QuoteCell label="最高" value={money(dayHigh)} className="upText" />
            <QuoteCell label="最低" value={money(dayLow)} className="downText" />
            <QuoteCell label="成交量" value={compactNumber(dayVolume)} />
            <QuoteCell label={quoteAmountLabel} value={compactNumber(quoteAmount)} />
          </div>
          <div className="miniKline">
            <div className="panelTitle klinePanelTitle">
              <h3>{periodLabel(activePeriod)} K线</h3>
              <span>{bars.length} BARS</span>
              <span>数据 {barSource}</span>
              <span>{dateRangeLabel(bars)}</span>
              {signalsEnabledForPeriod ? <span>主买{buySignalCount} 主卖{sellSignalCount}</span> : <span>当前周期不标买卖点</span>}
              {signalsEnabledForPeriod ? <span>反买{reboundBuyCount} 反卖{reboundSellCount}</span> : <span>仅15/30/60/日</span>}
              <CacheWarmAction activeSymbol={activeSymbol} provider={dataStatus.provider} label="刷新全量缓存" className="inlineCacheWarm" />
            </div>
            {focusBuy && (
              <div className="buyFocusNotice">
                <strong>买点聚焦</strong>
                {focusedBuySignal ? (
                  <span>{focusedBuySignal.time} / {money(focusedBuySignal.price)} / {focusedBuySignal.quality_label ?? activeStrategy}</span>
                ) : (
                  <span>当前策略暂无买点信号，仅保留图表查看。</span>
                )}
              </div>
            )}
            <div className="maCrossSummary">
              <strong className="maCrossHeading">{periodLabel(activePeriod)} · 当前 <b className={recentMaCrosses.state}>{maStateLabel(recentMaCrosses.state)}</b></strong>
              <span className="maDualConfirmation">
                <b>MA{recentMaCrosses.maLabel} 最近两次信号</b>
                {recentUpMaCrosses.length ? recentUpMaCrosses.map((cross, index) => (
                  <span className={`breakout signalRow${index + 1}`} key={`up-${cross.point.time}`}><i>向上{index + 1} · {upCrossLabel(cross.point.confirmation)} MA{cross.windows.join("/")}</i><em>{crossPointTime(cross.point)}</em><strong>{crossPointPrice(cross.point)}</strong></span>
                )) : <span className="breakout"><i>暂无向上信号</i><em>--</em><strong>--</strong></span>}
                {recentDownMaCrosses.length ? recentDownMaCrosses.map((cross, index) => (
                  <span className={`breakdown signalRow${index + 1}`} key={`down-${cross.point.time}`}><i>向下{index + 1} · {downCrossLabel(cross.point.confirmation)} MA{cross.windows.join("/")}</i><em>{crossPointTime(cross.point)}</em><strong>{crossPointPrice(cross.point)}</strong></span>
                )) : <span className="breakdown"><i>暂无向下信号</i><em>--</em><strong>--</strong></span>}
              </span>
            </div>
            {bars.length > 0 ? (
              <TradingChart
                bars={bars}
                markers={signalMarkers}
                maWindows={maWindows}
                indicators={indicators}
                controls={<div key="kline-controls"><KlineControls activeSymbol={activeSymbol} activePeriod={activePeriod} maQuery={maQuery} indicators={indicators} activeStrategy={activeStrategy} /></div>}
              />
            ) : (
              <div className="tvChartWrap">
                <div className="chartWindowBar">
                  <div className="chartEmbeddedControls">
                    <KlineControls activeSymbol={activeSymbol} activePeriod={activePeriod} maQuery={maQuery} indicators={indicators} activeStrategy={activeStrategy} />
                  </div>
                </div>
                <div className="emptyChart">该周期无原始行情，请刷新或接入更稳定数据源</div>
              </div>
            )}
          </div>
          <RunSampleButton />
        </section>

        <ExecutionRailTabs
          activeSymbol={activeSymbol}
          activePeriod={activePeriod}
          activeStrategy={activeStrategy}
          strategyParams={strategyParams}
          showTradeDetails={params?.detail === "trades"}
          referencePrice={referencePrice}
          orderQuantity={orders[0]?.quantity ?? "策略信号自动生成"}
          bidAskRows={bidAskRows}
          strategySignals={strategySignals}
          signalPerformance={signalPerformance}
          researchScore={researchScore}
          researchEventScoreTrace={researchEventScoreTrace}
          mainWaveOptimization={mainWaveOptimization.rows}
          mainWaveScan={mainWaveScan.candidates}
          shortSwingScan={shortSwingScan.candidates}
          mainWaveScanEnabled={scanEnabled}
          multiPeriodSignals={multiPeriodSignals}
          risk={risk}
          qmt={qmt}
          qmtChecklist={qmtChecklist}
          buyChecklist={buyChecklist}
        />
      </section>

      <BottomTerminalTabs
        activeSymbol={activeSymbol}
        positions={positions}
        closedPositions={closedPositions}
        orders={orders}
        fills={fills}
        timeline={timeline}
        bars={bars}
        runs={runs}
      />
    </main>
  );
}

function buildBuyChecklist(signal: StrategySignal | undefined, latestPrice: number, account: Account, risk: RiskStatus, position?: Position): BuyChecklist {
  if (!signal || signal.side !== "buy") return null;
  const deviation = signal.price ? latestPrice / signal.price - 1 : 0;
  const sizing = computeSuggestedBuySizing(account, risk, latestPrice, position);
  return {
    signalTime: signal.time,
    signalPrice: signal.price,
    latestPrice,
    deviation,
    chaseRisk: deviation > BUY_CHASE_RISK_PCT,
    suggestedAmount: sizing.suggestedAmount,
    suggestedQuantity: sizing.suggestedQuantity,
    holdingQuantity: position?.quantity || 0,
    holdingValue: position?.market_value || 0,
  };
}

function QuoteCell({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div>
      <span>{label}</span>
      <strong className={className}>{value}</strong>
    </div>
  );
}

function MainWaveParamStrip({ params }: { params: MainWaveStrategyParams }) {
  return (
    <div className="strategyParamStrip">
      <span>主升浪参数</span>
      <strong>突破 {params.breakout_lookback}</strong>
      <strong>量倍 {params.volume_multiplier.toFixed(1)}</strong>
      <strong>卖法 {mainWaveExitLabel(params.exit_mode)}</strong>
      <strong>止损 {(params.stop_loss_pct * 100).toFixed(0)}%</strong>
      <em>Paper Only</em>
    </div>
  );
}

function mainWaveExitLabel(value: string): string {
  if (value === "ma13_macd") return "MA13+MACD";
  if (value === "ma7_cross") return "MA7死叉";
  if (value === "ma77") return "MA77";
  return "全部";
}

type SectorContext = {
  id: string;
  code: string;
  name: string;
  description: string;
  leaders: DataSymbol[];
  symbols: DataSymbol[];
  up: number;
  down: number;
  flat: number;
  avgChange: number | null;
  totalVolume: number | null;
};

function SectorContextPanel({
  activeSymbol,
  context,
  coreOnly,
  indicators,
  maQuery,
  marketSort,
  period,
  strategy,
}: {
  activeSymbol: string;
  context: SectorContext;
  coreOnly: boolean;
  indicators: string[];
  maQuery: string;
  marketSort: string | undefined;
  period: string;
  strategy: string;
}) {
  const switchRows = sortSectorSymbols(coreOnly ? context.symbols.filter((row) => row.leader) : context.symbols, marketSort);
  return (
    <div className="sectorContextWrap">
      <div className="sectorContextPanel">
        <div>
          <span>当前板块</span>
          <strong><em>{context.code}</em>{context.name}</strong>
          <small>{context.description}</small>
        </div>
        <div>
          <span>核心股</span>
          <strong>{context.leaders.map((row) => `${row.symbol} ${row.name}`).join(" / ") || "--"}</strong>
          <small>点击左侧板块聚焦会切换到首个核心股</small>
        </div>
        <div className="sectorBreadth">
          <span>涨 <strong className="upText">{context.up}</strong></span>
          <span>跌 <strong className="downText">{context.down}</strong></span>
          <span>平 <strong>{context.flat}</strong></span>
          <span>均幅 <strong className={signedClass(context.avgChange)}>{context.avgChange === null ? "--" : signedPercent(context.avgChange)}</strong></span>
          <span>总量 <strong>{context.totalVolume === null ? "--" : compactNumber(context.totalVolume)}</strong></span>
        </div>
      </div>
      <div className="sectorSwitchBar">
        <span>板块切换</span>
        <a className={coreOnly ? "active mode" : "mode"} href={sectorModeHref(context.id, period, maQuery, indicators, marketSort, true, activeSymbol, strategy)}>核心</a>
        <a className={!coreOnly ? "active mode" : "mode"} href={sectorModeHref(context.id, period, maQuery, indicators, marketSort, false, activeSymbol, strategy)}>全部</a>
        {switchRows.map((row) => (
          <a key={row.symbol} className={row.symbol === activeSymbol ? "active" : ""} href={sectorSwitchHref(row.symbol, context.id, period, maQuery, indicators, marketSort, coreOnly, strategy)}>
            <strong>{row.symbol}</strong>
            <em>{row.name}</em>
            {row.leader ? <small>核心</small> : null}
            <small className={`dataStatusBadge ${quoteStatusClass(row.quote?.source)}`}>{quoteSourceLabel(row.quote?.source)}</small>
          </a>
        ))}
      </div>
    </div>
  );
}

function sectorModeHref(sectorId: string, period: string, maQuery: string, indicators: string[], marketSort: string | undefined, coreOnly: boolean, activeSymbol: string, strategy: string): string {
  return sectorSwitchHref(activeSymbol, sectorId, period, maQuery, indicators, marketSort, coreOnly, strategy);
}

function sortSectorSymbols(rows: DataSymbol[], marketSort: string | undefined): DataSymbol[] {
  if (marketSort === "volume_desc") return [...rows].sort((left, right) => nullableNumber(right.quote?.volume) - nullableNumber(left.quote?.volume));
  if (marketSort === "change_desc") return [...rows].sort((left, right) => nullableNumber(right.quote?.change_pct) - nullableNumber(left.quote?.change_pct));
  if (marketSort === "change_asc") return [...rows].sort((left, right) => nullableNumber(left.quote?.change_pct) - nullableNumber(right.quote?.change_pct));
  return rows;
}

function nullableNumber(value: number | null | undefined): number {
  return value ?? Number.NEGATIVE_INFINITY;
}

function sectorSwitchHref(symbol: string, sectorId: string, period: string, maQuery: string, indicators: string[], marketSort: string | undefined, coreOnly: boolean, strategy: string): string {
  const params = new URLSearchParams({
    symbol,
    period,
    ma: maQuery,
    indicators: indicators.join(","),
    strategy,
    view: "sector",
    sector: sectorId,
  });
  if (marketSort) params.set("market_sort", marketSort);
  if (coreOnly) params.set("core", "1");
  return `/trading?${params.toString()}`;
}

function findSectorContext(groups: MarketMonitorGroup[], activeSymbol: string, sectorId: string | undefined): SectorContext | null {
  const group = groups.find((row) => row.id === sectorId)
    ?? groups.find((row) => row.mode === "sector" && row.symbols.some((symbol) => symbol.symbol === activeSymbol));
  if (!group || group.mode !== "sector") return null;
  const changes = group.symbols.map((row) => row.quote?.change_pct).filter((value): value is number => typeof value === "number");
  const totalVolume = group.symbols.reduce((total, row) => total + (row.quote?.volume ?? 0), 0);
  return {
    id: group.id,
    code: group.code ?? "SECTOR",
    name: group.name,
    description: group.description ?? "板块内个股联动",
    leaders: group.symbols.filter((row) => row.leader),
    symbols: group.symbols,
    up: changes.filter((value) => value > 0).length,
    down: changes.filter((value) => value < 0).length,
    flat: changes.filter((value) => value === 0).length,
    avgChange: changes.length > 0 ? changes.reduce((total, value) => total + value, 0) / changes.length : null,
    totalVolume: totalVolume > 0 ? totalVolume : null,
  };
}

function signedClass(value: number | null): string {
  if ((value ?? 0) > 0) return "upText";
  if ((value ?? 0) < 0) return "downText";
  return "mutedText";
}

function quoteSourceLabel(source: string | null | undefined): string {
  if (source === "cache") return "CACHE";
  if (source === "csv") return "CSV";
  if (!source || source === "none") return "NO DATA";
  return source.toUpperCase();
}

function quoteStatusClass(source: string | null | undefined): string {
  if (source === "cache") return "statusCache";
  if (source === "csv") return "statusCsv";
  return "statusMissing";
}

function DataQualityAlert({ quality }: { quality: DataQuality }) {
  if (quality.severity === "ok") return null;
  return (
    <div className={`dataQualityAlert ${quality.severity === "danger" ? "danger" : "warning"}`}>
      <strong>{quality.severity === "danger" ? "数据风险" : "数据提醒"}</strong>
      <span>来源 {quality.source} / {quality.rows} 根 / {quality.first_date ?? "--"} → {quality.latest_date ?? "--"}</span>
      {quality.issues.slice(0, 3).map((issue) => <em key={issue.code}>{issue.message}</em>)}
    </div>
  );
}

function detectDataGap(bars: Bar[], period: string): { hasGap: boolean; label: string; gaps: { from: string; to: string; days: number }[] } {
  if (bars.length < 2) return { hasGap: false, label: "缺口 --", gaps: [] };
  if (["1m", "5m", "15m", "30m", "60m"].includes(period)) return { hasGap: false, label: "缺口 未检测", gaps: [] };
  const threshold = period === "day" ? 7 : period === "week" ? 14 : period === "month" ? 45 : 370;
  let maxGap = 0;
  const gaps: { from: string; to: string; days: number }[] = [];
  for (let index = 1; index < bars.length; index += 1) {
    const previous = Date.parse(bars[index - 1].trade_date);
    const current = Date.parse(bars[index].trade_date);
    if (!Number.isFinite(previous) || !Number.isFinite(current)) continue;
    const days = Math.round((current - previous) / 86400000);
    if (days > threshold) gaps.push({ from: bars[index - 1].trade_date, to: bars[index].trade_date, days });
    maxGap = Math.max(maxGap, days);
  }
  return {
    hasGap: gaps.length > 0,
    label: gaps.length > 0 ? `缺口 ${gaps.length}处 最大${maxGap}天` : `缺口 0 最大${maxGap}天`,
    gaps,
  };
}

function normalizePeriod(value: string | undefined): string {
  const period = value?.toLowerCase();
  if (period && ["1m", "5m", "15m", "30m", "60m", "day", "week", "month", "year"].includes(period)) return period;
  return "day";
}

function normalizeStrategy(value: string | undefined): string {
  if (value === "short_swing_1_2d") return value;
  if (value === "ma_reversion_w_macd") return value;
  if (value === "main_wave_trend") return "main_wave_trend_v2";
  if (value === "main_wave_trend_v2") return value;
  if (value === "main_wave_trend_v3") return value;
  return "main_wave_trend_v2";
}

function isMainWaveStrategy(value: string): boolean {
  return value === "main_wave_trend_v2" || value === "main_wave_trend_v3";
}

function normalizeMainWaveParams(params: Awaited<TradingPageProps["searchParams"]>): MainWaveStrategyParams {
  return {
    breakout_lookback: boundedNumber(params?.breakout_lookback, 20, 5, 120),
    volume_multiplier: boundedNumber(params?.volume_multiplier, 1.2, 0.5, 5),
    exit_mode: ["any", "ma13_macd", "ma7_cross", "ma77"].includes(params?.exit_mode ?? "") ? String(params?.exit_mode) : "any",
    stop_loss_pct: boundedNumber(params?.stop_loss_pct, 0, 0, 0.3),
  };
}

function strategyParamQuery(strategy: string, params: MainWaveStrategyParams): string {
  if (strategy !== "main_wave_trend") return "";
  const query = new URLSearchParams({
    breakout_lookback: String(params.breakout_lookback),
    volume_multiplier: String(params.volume_multiplier),
    exit_mode: params.exit_mode,
    stop_loss_pct: String(params.stop_loss_pct),
  });
  return `&${query.toString()}`;
}

function boundedNumber(value: string | undefined, fallback: number, min: number, max: number): number {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.min(Math.max(parsed, min), max);
}

function historyLimit(period: string): number {
  return ["day", "week", "month", "year"].includes(period) ? 20000 : 5000;
}

function periodLabel(value: string): string {
  return {
    "1m": "1分",
    "5m": "5分",
    "15m": "15分",
    "30m": "30分钟",
    "60m": "小时",
    day: "日K",
    week: "周K",
    month: "月K",
    year: "年K",
  }[value] ?? "日K";
}

type CrossConfirmation = "trend" | "rebound" | "pullback" | "pending" | "failed";
type MaCrossPoint = { time: string; price: number; confirmed: boolean; confirmation: CrossConfirmation };
type MaLevelCross = {
  window: number;
  breakout: MaCrossPoint | null;
  breakdown: MaCrossPoint | null;
  latestUpCross: MaCrossPoint | null;
  latestDownCross: MaCrossPoint | null;
};
type LatestDirectionalMaCross = { windows: number[]; point: MaCrossPoint };
type MaCrossEvent = { window: number; point: MaCrossPoint };
type MaState = "above_both" | "below_both" | "mixed" | "missing";
const crossTrendLookbackBars = 20;
const crossHoldConfirmBars = 2;

function recentDualMaCrosses(rows: Bar[], maWindows: number[]): { breakout: MaCrossPoint | null; breakdown: MaCrossPoint | null; levels: MaLevelCross[]; recentUpCrosses: LatestDirectionalMaCross[]; recentDownCrosses: LatestDirectionalMaCross[]; maLabel: string; state: MaState } {
  const windows = [...maWindows].sort((left, right) => left - right).slice(-2);
  const maLabel = windows.length === 2 ? windows.join("/") : windows.join("/") || "--";
  const emptyLevels = windows.map((window) => ({ window, breakout: null, breakdown: null, latestUpCross: null, latestDownCross: null }));
  if (windows.length < 2 || rows.length < windows[1] + 1) return { breakout: null, breakdown: null, levels: emptyLevels, recentUpCrosses: [], recentDownCrosses: [], maLabel, state: "missing" };
  const closes = rows.map((row) => row.close);
  const valuesByWindow = new Map(windows.map((window) => [window, movingAverageValues(closes, window)]));
  const shortValues = valuesByWindow.get(windows[0])!;
  const longValues = valuesByWindow.get(windows[1])!;
  const levels: MaLevelCross[] = windows.map((window) => ({ window, breakout: null, breakdown: null, latestUpCross: null, latestDownCross: null }));
  const upEvents: MaCrossEvent[] = [];
  const downEvents: MaCrossEvent[] = [];
  let breakout: MaCrossPoint | null = null;
  let breakdown: MaCrossPoint | null = null;
  for (let index = 1; index < rows.length; index += 1) {
    for (const level of levels) {
      const values = valuesByWindow.get(level.window)!;
      const current = values[index];
      const previous = values[index - 1];
      if (current == null || previous == null) continue;
      if (closes[index - 1] <= previous && closes[index] > current) {
        const confirmation = crossConfirmation(closes, [values], index, "breakout");
        const point = { time: rows[index].trade_date, price: closes[index], confirmed: ["trend", "rebound"].includes(confirmation), confirmation };
        upEvents.push({ window: level.window, point });
        level.latestUpCross = point;
        if (point.confirmed) level.breakout = point;
      }
      if (closes[index - 1] >= previous && closes[index] < current) {
        const confirmation = crossConfirmation(closes, [values], index, "breakdown");
        const point = { time: rows[index].trade_date, price: closes[index], confirmed: ["trend", "pullback"].includes(confirmation), confirmation };
        downEvents.push({ window: level.window, point });
        level.latestDownCross = point;
        if (point.confirmed) level.breakdown = point;
      }
    }
    const currentShort = shortValues[index];
    const currentLong = longValues[index];
    const previousShort = shortValues[index - 1];
    const previousLong = longValues[index - 1];
    if (currentShort == null || currentLong == null || previousShort == null || previousLong == null) continue;
    const previouslyAbove = closes[index - 1] > previousShort && closes[index - 1] > previousLong;
    const currentlyAbove = closes[index] > currentShort && closes[index] > currentLong;
    const previouslyBelow = closes[index - 1] < previousShort && closes[index - 1] < previousLong;
    const currentlyBelow = closes[index] < currentShort && closes[index] < currentLong;
    const upConfirmation = crossConfirmation(closes, [shortValues, longValues], index, "breakout");
    const downConfirmation = crossConfirmation(closes, [shortValues, longValues], index, "breakdown");
    if (!previouslyAbove && currentlyAbove && ["trend", "rebound"].includes(upConfirmation)) breakout = { time: rows[index].trade_date, price: closes[index], confirmed: true, confirmation: upConfirmation };
    if (!previouslyBelow && currentlyBelow && ["trend", "pullback"].includes(downConfirmation)) breakdown = { time: rows[index].trade_date, price: closes[index], confirmed: true, confirmation: downConfirmation };
  }
  const latestIndex = rows.length - 1;
  const latestShort = shortValues[latestIndex];
  const latestLong = longValues[latestIndex];
  const state: MaState = latestShort == null || latestLong == null
    ? "missing"
    : closes[latestIndex] > latestShort && closes[latestIndex] > latestLong
      ? "above_both"
      : closes[latestIndex] < latestShort && closes[latestIndex] < latestLong
        ? "below_both"
        : "mixed";
  return {
    breakout,
    breakdown,
    levels,
    recentUpCrosses: recentDirectionalMaCrosses(upEvents),
    recentDownCrosses: recentDirectionalMaCrosses(downEvents),
    maLabel,
    state,
  };
}

function recentDirectionalMaCrosses(events: MaCrossEvent[]): LatestDirectionalMaCross[] {
  const byTime = new Map<string, LatestDirectionalMaCross>();
  for (const event of events) {
    const existing = byTime.get(event.point.time);
    if (existing) {
      existing.windows.push(event.window);
      const confirmation = mergeCrossConfirmation(existing.point.confirmation, event.point.confirmation);
      existing.point = { ...existing.point, confirmation, confirmed: !["pending", "failed"].includes(confirmation) };
    } else {
      byTime.set(event.point.time, { windows: [event.window], point: event.point });
    }
  }
  return [...byTime.values()]
    .sort((left, right) => right.point.time.localeCompare(left.point.time))
    .slice(0, 2)
    .map((cross) => ({ ...cross, windows: [...new Set(cross.windows)].sort((left, right) => left - right) }));
}

function mergeCrossConfirmation(left: CrossConfirmation, right: CrossConfirmation): CrossConfirmation {
  const priority: Record<CrossConfirmation, number> = { trend: 1, rebound: 2, pullback: 2, pending: 3, failed: 4 };
  return priority[right] > priority[left] ? right : left;
}

function trendConfirmsCross(closes: number[], index: number, direction: "breakout" | "breakdown"): boolean {
  if (index < 1) return false;
  const start = Math.max(0, index - crossTrendLookbackBars);
  const prior = closes.slice(start, index);
  if (!prior.length) return false;
  const sample = Math.min(5, Math.max(1, Math.floor(prior.length / 2)));
  const earlyAverage = average(prior.slice(0, sample));
  const lateAverage = average(prior.slice(-sample));
  if (direction === "breakout") return closes[index] > closes[index - 1] && lateAverage >= earlyAverage;
  return closes[index] < closes[index - 1] && lateAverage <= earlyAverage;
}

function crossConfirmation(closes: number[], valuesByWindow: Array<Array<number | null>>, index: number, direction: "breakout" | "breakdown"): CrossConfirmation {
  if (trendConfirmsCross(closes, index, direction)) return "trend";
  const confirmEnd = index + crossHoldConfirmBars;
  if (confirmEnd <= closes.length) {
    const holds = Array.from({ length: crossHoldConfirmBars }, (_, offset) => index + offset).every((barIndex) =>
      valuesByWindow.every((values) => values[barIndex] != null && (direction === "breakout" ? closes[barIndex] > values[barIndex]! : closes[barIndex] < values[barIndex]!)),
    );
    if (holds) return direction === "breakout" ? "rebound" : "pullback";
  }
  const opposite = direction === "breakout" ? "breakdown" : "breakout";
  for (let barIndex = index + 1; barIndex < closes.length; barIndex += 1) {
    const crossedBack = valuesByWindow.every((values) => values[barIndex] != null && (direction === "breakout" ? closes[barIndex] < values[barIndex]! : closes[barIndex] > values[barIndex]!));
    if (crossedBack && priorTrendConfirms(closes, barIndex, opposite)) return "failed";
  }
  return "pending";
}

function priorTrendConfirms(closes: number[], index: number, direction: "breakout" | "breakdown"): boolean {
  const prior = closes.slice(Math.max(0, index - crossTrendLookbackBars), index);
  if (!prior.length) return false;
  const sample = Math.min(5, Math.max(1, Math.floor(prior.length / 2)));
  const earlyAverage = average(prior.slice(0, sample));
  const lateAverage = average(prior.slice(-sample));
  return direction === "breakout" ? lateAverage >= earlyAverage : lateAverage <= earlyAverage;
}

function average(values: number[]): number {
  return values.reduce((total, value) => total + value, 0) / values.length;
}

function movingAverageValues(values: number[], window: number): Array<number | null> {
  let running = 0;
  return values.map((value, index) => {
    running += value;
    if (index >= window) running -= values[index - window];
    return index + 1 >= window ? running / window : null;
  });
}

function crossPointTime(point: MaCrossPoint | null): string {
  return point ? formatEventTime(point.time) : "--";
}

function crossPointPrice(point: MaCrossPoint | null): string {
  return point ? money(point.price) : "--";
}

function dualPointTitle(point: MaCrossPoint | null, direction: "breakout" | "breakdown"): string {
  if (!point) return direction === "breakout" ? "暂无双线站上" : "暂无双线跌破";
  return direction === "breakout" ? upCrossLabel(point.confirmation) : downCrossLabel(point.confirmation);
}

function upCrossLabel(confirmation: CrossConfirmation): string {
  return { trend: "向上突破·趋势确认", rebound: "反抽确认·站上均线", pullback: "向上突破", pending: "向上穿越·反抽未确认", failed: "反抽失败·后续跌破" }[confirmation];
}

function downCrossLabel(confirmation: CrossConfirmation): string {
  return { trend: "向下跌破·趋势确认", pullback: "跌破确认·站到均线下", rebound: "向下跌破", pending: "向下穿越·回踩未确认", failed: "回踩失败·后续重回均线上" }[confirmation];
}

function maStateLabel(state: MaState): string {
  return { above_both: "双线上", below_both: "双线下", mixed: "双线之间", missing: "数据不足" }[state];
}

function formatEventTime(value: string): string {
  return value.length >= 16 ? value.slice(0, 16) : value;
}

function dateRangeLabel(rows: Bar[]): string {
  if (rows.length === 0) return "--";
  return `${rows[0].trade_date} → ${rows[rows.length - 1].trade_date}`;
}

function normalizeMa(value: string | undefined): number[] {
  const windows = (value ?? "7,13,77,99")
    .split(/[,\uff0c]/)
    .map((item) => Number.parseInt(item.trim(), 10))
    .filter((item) => Number.isFinite(item) && item > 1 && item <= 250);
  const unique = [...new Set(windows)].slice(0, 5);
  return unique.length > 0 ? unique : [7, 13, 77, 99];
}

function normalizeIndicators(value: string | undefined): string[] {
  const allowed = new Set(["ma", "boll", "macd", "volume"]);
  const rows = (value ?? "ma,volume,macd")
    .split(",")
    .map((item) => item.trim().toLowerCase())
    .filter((item) => allowed.has(item));
  return [...new Set(rows)].length > 0 ? [...new Set(rows)] : ["ma", "volume", "macd"];
}

function symbolName(symbol: string, symbols: DataSymbol[], positions: Position[]): string {
  return symbols.find((row) => row.symbol === symbol)?.name
    ?? positions.find((row) => row.symbol === symbol)?.name
    ?? symbol;
}

function providerRecommendation(provider: string, providers: DataProviderOption[]): string {
  if (provider === "akshare") return "验证/备用；生产建议 Tushare/QMT";
  return providers.find((row) => row.id === provider)?.role ?? "未配置";
}

function marketDataSourceLabel(source: string): string {
  return { tencent: "腾讯原生", sina: "新浪兜底", akshare: "AkShare", eastmoney: "东方财富", hybrid: "混合源" }[source] ?? source;
}

function ProviderStatusMatrix({ dataStatus, providers, qmt }: { dataStatus: DataStatus; providers: DataProviderOption[]; qmt: QmtStatus }) {
  const rows = providers.filter((row) => row.id !== "joinquant").map((row) => ({
    ...row,
    ready: providerReady(row, dataStatus, qmt),
    detail: providerDetail(row, dataStatus, qmt),
  }));
  return (
    <>
      <div className="providerMatrix">
        {rows.map((row) => (
          <div key={row.id} className={row.id === dataStatus.provider ? "active" : ""}>
            <strong>{row.name}</strong>
            <span>{providerMode(row)}</span>
            <em className={row.enabled ? "upText" : "mutedText"}>{row.enabled ? "启用" : "关闭"}</em>
            <em className={row.configured ? "upText" : "downText"}>{row.configured ? "已配置" : "未配置"}</em>
            <em className={row.ready ? "upText" : "mutedText"}>{providerReadyLabel(row.id, row.ready)}</em>
            <small>{row.detail}</small>
          </div>
        ))}
      </div>
      <div className="providerConfig">
        <span>当前源：{dataStatus.provider}</span>
        <span>路径：{dataStatus.path}</span>
        <span>用途：AkShare验证/缓存，Tushare研究，QMT交易时主线</span>
      </div>
    </>
  );
}

function providerMode(row: DataProviderOption): string {
  if (row.realtime_fit === "primary") return "交易时主线";
  if (row.realtime_fit === "backup") return "验证/备用";
  return "研究/回测";
}

function providerReady(row: DataProviderOption, dataStatus: DataStatus, qmt: QmtStatus): boolean {
  if (row.id === "akshare") return dataStatus.provider === "akshare" && dataStatus.ready_for_real_market;
  if (row.id === "tushare") return dataStatus.provider === "tushare" && dataStatus.tushare_enabled && dataStatus.tushare_token_set;
  if (row.id === "qmt") return qmt.market_data.connected;
  return false;
}

function providerReadyLabel(id: string, ready: boolean): string {
  if (id === "qmt") return ready ? "已连接" : "未连接";
  return ready ? "就绪" : "未就绪";
}

function providerDetail(row: DataProviderOption, dataStatus: DataStatus, qmt: QmtStatus): string {
  if (row.id === "akshare") return `包 ${dataStatus.akshare_installed ? "已安装" : "缺失"} / ${dataStatus.akshare_enabled ? "允许联网" : "未启用"}`;
  if (row.id === "tushare") return `Token ${dataStatus.tushare_token_set ? "已配置" : "缺失"} / ${dataStatus.tushare_enabled ? "启用" : "关闭"}`;
  if (row.id === "qmt") return `行情 ${qmt.market_data.status} / 客户端 ${qmt.client_path_set ? "已配置" : "缺失"}`;
  return row.note;
}
