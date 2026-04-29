import { BottomTerminalTabs } from "../components/BottomTerminalTabs";
import { CacheStatusPanel, CacheWarmAction } from "../components/CacheStatusPanel";
import { ExecutionRailTabs } from "../components/ExecutionRailTabs";
import { KlineControls } from "../components/KlineControls";
import { MarketMonitor } from "../components/MarketMonitor";
import { RunSampleButton } from "../components/RunSampleButton";
import { SymbolSearchForm } from "../components/SymbolSearchForm";
import { TradingChart } from "../components/TradingChart";
import { TradingHotkeys } from "../components/TradingHotkeys";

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

type CacheStatus = {
  path: string;
  total: number;
  ready: number;
  missing: number;
  symbols: {
    symbol: string;
    cached: boolean;
    rows?: number;
    first_date?: string | null;
    latest_date?: string | null;
    latest_close?: number | null;
  }[];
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
  execution_status?: "pending" | "executed" | "risk_rejected" | string;
  order_id?: number | null;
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

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

type TradingPageProps = {
  searchParams?: Promise<{ symbol?: string; period?: string; ma?: string; indicators?: string; sector?: string; market_sort?: string; core?: string }>;
};

async function fetchJson<T>(path: string, fallback: T): Promise<T> {
  try {
    const response = await fetch(`${apiBase}${path}`, { cache: "no-store" });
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

export default async function TradingPage({ searchParams }: TradingPageProps) {
  const params = await searchParams;
  const [risk, account, positions, closedPositions, orders, fills, timeline, report, runs, symbols, marketMonitor, cacheStatus, dataStatus, providers, qmt, qmtChecklist] = await Promise.all([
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
    fetchJson<CacheStatus>("/data/cache/status", { path: "", total: 0, ready: 0, missing: 0, symbols: [] }),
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
  const activeName = symbolName(activeSymbol, symbols, positions);
  const activePeriod = normalizePeriod(params?.period);
  const maWindows = normalizeMa(params?.ma);
  const maQuery = maWindows.join(",");
  const indicators = normalizeIndicators(params?.indicators);
  const barLimit = historyLimit(activePeriod);
  const bars = await fetchJson<Bar[]>(`/data/bars?symbol=${activeSymbol}&period=${activePeriod}&limit=${barLimit}`, []);
  const dataQuality = await fetchJson<DataQuality>(
    `/data/bars/quality?symbol=${activeSymbol}&period=${activePeriod}`,
    { severity: "warning", source: "unknown", rows: 0, first_date: null, latest_date: null, issues: [{ level: "warning", code: "unavailable", message: "数据质量状态读取失败。" }] },
  );
  const strategySignals = await fetchJson<StrategySignal[]>(
    `/signals/status?symbol=${activeSymbol}&period=${activePeriod}&limit=5000&strategy=moving_average_cross`,
    [],
  );
  const latestBar = bars.at(-1);
  const firstBar = bars.at(0);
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
  const dataGap = detectDataGap(bars, activePeriod);
  const sectorContext = findSectorContext(marketMonitor, activeSymbol, params?.sector);
  const signalMarkers = strategySignals.map((signal) => ({
    time: signal.time,
    side: signal.side,
    text: `${signal.side === "buy" ? "买" : "卖"} ${money(signal.price)}`,
  }));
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
          <span className={risk.manual_stop ? "statusPill danger" : "statusPill safe"}>
            {risk.manual_stop ? "手动停止 ON" : "模拟交易 ON"}
          </span>
          <span className="statusPill muted">实盘 OFF</span>
        </div>
      </section>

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
      <TradingHotkeys activeSymbol={activeSymbol} />

      <section className="proDeskGrid">
        <aside className="terminalPanel marketRail">
          <div className="panelTitle">
            <h2>市场监控</h2>
            <span>点击切换 / 不滚动跳页</span>
          </div>
          <SymbolSearchForm symbol={activeSymbol} />
          <MarketMonitor activeSymbol={activeSymbol} focusSymbols={symbols} groups={marketMonitor} provider={dataStatus.provider} />
          <CacheStatusPanel activeSymbol={activeSymbol} provider={dataStatus.provider} status={cacheStatus} />
          <div className="marketStats">
            <div><span>开盘</span><strong>{money(dayOpen)}</strong></div>
            <div><span>最高</span><strong className="upText">{money(dayHigh)}</strong></div>
            <div><span>最低</span><strong className="downText">{money(dayLow)}</strong></div>
            <div><span>昨收</span><strong>{previousBar ? money(previousBar.close) : "--"}</strong></div>
          </div>
          <div className="providerList">
            <div className="panelTitle subTitle"><h3>行情源状态</h3><a href="/data-sources">能力页</a></div>
            <ProviderStatusMatrix dataStatus={dataStatus} providers={providers} qmt={qmt} />
          </div>
        </aside>

        <section className="terminalPanel chartDeck">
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
              coreOnly={params?.core === "1"}
            />
          )}
          <KlineControls activeSymbol={activeSymbol} activePeriod={activePeriod} maQuery={maQuery} indicators={indicators} />
          <div className="tickerTape">
            <strong>{activeSymbol}</strong>
            <span>{activeName}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{money(referencePrice)}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{quoteDelta >= 0 ? "+" : ""}{money(quoteDelta)}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{signedPercent(quoteChange)}</span>
            <span>{dataStatus.provider.toUpperCase()}</span>
          </div>
          <div className="quoteBoard">
            <QuoteCell label="今开" value={money(dayOpen)} className={dayOpen >= previousClose ? "upText" : "downText"} />
            <QuoteCell label="昨收" value={money(previousClose)} />
            <QuoteCell label="最高" value={money(dayHigh)} className="upText" />
            <QuoteCell label="最低" value={money(dayLow)} className="downText" />
            <QuoteCell label="成交量" value={compactNumber(dayVolume)} />
            <QuoteCell label={quoteAmountLabel} value={compactNumber(quoteAmount)} />
            <QuoteCell label="K线数量" value={`${bars.length}`} />
            <QuoteCell label="策略收益" value={latestRun ? signedPercent(latestRun.return_rate) : "--"} className={(latestRun?.return_rate ?? 0) >= 0 ? "upText" : "downText"} />
          </div>
          <div className="miniKline">
            <div className="panelTitle klinePanelTitle">
              <h3>{periodLabel(activePeriod)} K线</h3>
              <span>{bars.length} BARS</span>
              <CacheWarmAction activeSymbol={activeSymbol} provider={dataStatus.provider} label="刷新全量缓存" className="inlineCacheWarm" />
            </div>
            <DataQualityAlert quality={dataQuality} />
            <div className="dataCoverage">
              <span>周期 {periodLabel(activePeriod)}</span>
              <span>起始 {firstBar?.trade_date ?? "--"}</span>
              <span>结束 {latestBar?.trade_date ?? "--"}</span>
              <span className={dataGap.hasGap ? "downText" : "upText"}>{dataGap.label}</span>
            </div>
            <details className="dataGapDetails">
              <summary>查看数据明细</summary>
              <div>
                {dataGap.gaps.length > 0 ? dataGap.gaps.slice(0, 8).map((gap) => (
                  <span key={`${gap.from}-${gap.to}`}>{gap.from} → {gap.to} / {gap.days}天</span>
                )) : <span>无异常区间</span>}
              </div>
            </details>
            {bars.length > 0 ? <TradingChart bars={bars} markers={signalMarkers} maWindows={maWindows} indicators={indicators} /> : <div className="emptyChart">暂无K线数据</div>}
          </div>
          <RunSampleButton />
        </section>

        <ExecutionRailTabs
          activeSymbol={activeSymbol}
          activePeriod={activePeriod}
          referencePrice={referencePrice}
          orderQuantity={orders[0]?.quantity ?? "策略信号自动生成"}
          bidAskRows={bidAskRows}
          strategySignals={strategySignals}
          risk={risk}
          qmt={qmt}
          qmtChecklist={qmtChecklist}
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

function QuoteCell({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div>
      <span>{label}</span>
      <strong className={className}>{value}</strong>
    </div>
  );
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
}: {
  activeSymbol: string;
  context: SectorContext;
  coreOnly: boolean;
  indicators: string[];
  maQuery: string;
  marketSort: string | undefined;
  period: string;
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
        <a className={coreOnly ? "active mode" : "mode"} href={sectorModeHref(context.id, period, maQuery, indicators, marketSort, true, activeSymbol)}>核心</a>
        <a className={!coreOnly ? "active mode" : "mode"} href={sectorModeHref(context.id, period, maQuery, indicators, marketSort, false, activeSymbol)}>全部</a>
        {switchRows.map((row) => (
          <a key={row.symbol} className={row.symbol === activeSymbol ? "active" : ""} href={sectorSwitchHref(row.symbol, context.id, period, maQuery, indicators, marketSort, coreOnly)}>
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

function sectorModeHref(sectorId: string, period: string, maQuery: string, indicators: string[], marketSort: string | undefined, coreOnly: boolean, activeSymbol: string): string {
  return sectorSwitchHref(activeSymbol, sectorId, period, maQuery, indicators, marketSort, coreOnly);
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

function sectorSwitchHref(symbol: string, sectorId: string, period: string, maQuery: string, indicators: string[], marketSort: string | undefined, coreOnly: boolean): string {
  const params = new URLSearchParams({
    symbol,
    period,
    ma: maQuery,
    indicators: indicators.join(","),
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

function normalizeMa(value: string | undefined): number[] {
  const windows = (value ?? "5,10,20")
    .split(/[,\uff0c]/)
    .map((item) => Number.parseInt(item.trim(), 10))
    .filter((item) => Number.isFinite(item) && item > 1 && item <= 250);
  const unique = [...new Set(windows)].slice(0, 5);
  return unique.length > 0 ? unique : [5, 10, 20];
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
