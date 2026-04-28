import { BottomTerminalTabs } from "../components/BottomTerminalTabs";
import { ExecuteSignalButton } from "../components/ExecuteSignalButton";
import { KlineControls } from "../components/KlineControls";
import { MarketMonitor } from "../components/MarketMonitor";
import { ManualStopButton } from "../components/ManualStopButton";
import { RunSampleButton } from "../components/RunSampleButton";
import { SymbolSearchForm } from "../components/SymbolSearchForm";
import { TradingChart } from "../components/TradingChart";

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
};

type DataSymbol = {
  symbol: string;
  name: string;
  source: string;
};

type MarketMonitorGroup = {
  id: string;
  name: string;
  mode: string;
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

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

type TradingPageProps = {
  searchParams?: Promise<{ symbol?: string; period?: string; ma?: string; indicators?: string }>;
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

function normalizeSymbol(value: string | undefined): string | undefined {
  const text = value?.trim().toUpperCase();
  if (!text) return undefined;
  if (text.includes(".")) return text;
  if (/^[69]/.test(text)) return `${text}.SH`;
  return `${text}.SZ`;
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
  const bars = await fetchJson<Bar[]>(`/data/bars?symbol=${activeSymbol}&period=${activePeriod}&limit=5000`, []);
  const strategySignals = await fetchJson<StrategySignal[]>(
    `/signals/status?symbol=${activeSymbol}&period=${activePeriod}&limit=5000&strategy=moving_average_cross`,
    [],
  );
  const latestBar = bars.at(-1);
  const previousBar = bars.at(-2);
  const referencePrice = latestBar?.close ?? fills[0]?.price ?? positions[0]?.avg_cost ?? 12;
  const quoteChange = previousBar ? (referencePrice - previousBar.close) / previousBar.close : latestRun?.return_rate ?? 0;
  const dayHigh = latestBar?.high ?? referencePrice;
  const dayLow = latestBar?.low ?? referencePrice;
  const dayOpen = latestBar?.open ?? referencePrice;
  const dayVolume = latestBar?.volume ?? 0;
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

      <section className="proDeskGrid">
        <aside className="terminalPanel marketRail">
          <div className="panelTitle">
            <h2>市场监控</h2>
            <span>点击切换 / 不滚动跳页</span>
          </div>
          <SymbolSearchForm symbol={activeSymbol} />
          <MarketMonitor activeSymbol={activeSymbol} focusSymbols={symbols} groups={marketMonitor} />
          <div className="marketStats">
            <div><span>开盘</span><strong>{money(dayOpen)}</strong></div>
            <div><span>最高</span><strong className="upText">{money(dayHigh)}</strong></div>
            <div><span>最低</span><strong className="downText">{money(dayLow)}</strong></div>
            <div><span>昨收</span><strong>{previousBar ? money(previousBar.close) : "--"}</strong></div>
          </div>
          <div className="providerList">
            <div className="panelTitle subTitle"><h3>行情源方案</h3><span>PROVIDER</span></div>
            {providers.map((row) => (
              <div key={row.id} className={row.id === dataStatus.provider ? "active" : ""}>
                <strong>{row.name}</strong>
                <span>{row.role}</span>
                <em>{providerBadges(row)}</em>
                <small>{row.note}</small>
              </div>
            ))}
            <div className="providerConfig">
              <span>当前：{dataStatus.provider}</span>
              <span>路径：{dataStatus.path}</span>
              <span>Tushare：{dataStatus.tushare_enabled ? "启用" : "关闭"} / Token {dataStatus.tushare_token_set ? "已配置" : "未配置"}</span>
            </div>
          </div>
        </aside>

        <section className="terminalPanel chartDeck">
          <div className="panelTitle">
            <h2>K线 / 策略监控</h2>
            <span>{activeSymbol} {activeName}</span>
          </div>
          <KlineControls activeSymbol={activeSymbol} activePeriod={activePeriod} maQuery={maQuery} indicators={indicators} />
          <div className="tickerTape">
            <strong>{activeSymbol}</strong>
            <span>{activeName}</span>
            <span className={quoteChange >= 0 ? "upText" : "downText"}>{signedPercent(quoteChange)}</span>
            <span>最新 {money(referencePrice)}</span>
          </div>
          <div className="quoteBoard">
            <div>
              <span>标的</span>
              <strong>{activeSymbol} {activeName}</strong>
            </div>
            <div>
              <span>策略</span>
              <strong>{latestRun?.strategy ?? "等待运行"}</strong>
            </div>
            <div>
              <span>收益率</span>
              <strong className={(latestRun?.return_rate ?? 0) >= 0 ? "upText" : "downText"}>
                {latestRun ? `${(latestRun.return_rate * 100).toFixed(2)}%` : "--"}
              </strong>
            </div>
          </div>
          <div className="miniKline">
            <div className="panelTitle"><h3>{periodLabel(activePeriod)} K线</h3><span>{bars.length} BARS</span></div>
            {bars.length > 0 ? <TradingChart bars={bars} markers={signalMarkers} maWindows={maWindows} indicators={indicators} /> : <div className="emptyChart">暂无K线数据</div>}
          </div>
          <RunSampleButton />
        </section>

        <aside className="terminalPanel executionRail">
          <div className="panelTitle"><h2>交易执行</h2><span>SIM ONLY</span></div>
          <div className="ticketTabs"><span className="active">买入</span><span>卖出</span><span>撤单</span></div>
          <label>证券代码<input value={activeSymbol} readOnly /></label>
          <label>委托价格<input value={money(referencePrice)} readOnly /></label>
          <label>委托数量<input value={orders[0]?.quantity ?? "策略信号自动生成"} readOnly /></label>
          <label>执行通道<input value="Paper Broker" readOnly /></label>
          <p>策略只产生信号，订单必须经过风控后进入 Paper Broker。</p>
          <ExecuteSignalButton symbol={activeSymbol} period={activePeriod} />
          <div className="panelTitle subTitle"><h3>五档盘口</h3><span>DERIVED</span></div>
          <div className="orderBook">
            {bidAskRows.map(([level, price, quantity]) => (
              <div key={level} className={level.startsWith("买") ? "bidRow" : "askRow"}>
                <span>{level}</span>
                <strong>{money(price)}</strong>
                <em>{quantity}</em>
              </div>
            ))}
          </div>
          <div className="panelTitle subTitle"><h3>策略信号</h3><span>{strategySignals.length} SIGNALS</span></div>
          <div className="signalList">
            {strategySignals.slice(-4).reverse().map((signal) => (
              <div key={`${signal.time}-${signal.side}`}>
                <strong>{signal.time} {signal.side === "buy" ? "买入" : "卖出"} {money(signal.price)}</strong>
                <span className={`signalBadge ${signalStatusClass(signal.execution_status)}`}>{signalStatusLabel(signal.execution_status)}</span>
              </div>
            ))}
            {strategySignals.length === 0 && <span className="signalEmpty">暂无标准信号</span>}
          </div>
          <div className="panelTitle subTitle"><h3>风控台</h3><span>{risk.live_trading_enabled ? "LIVE ENABLED" : "LIVE BLOCKED"}</span></div>
          <div className="riskMeter">
            <span style={{ width: `${Math.min(100, risk.max_total_position_ratio * 100)}%` }} />
          </div>
          <div className="riskItems">
            <span>最大单笔 {risk.max_order_quantity}</span>
            <span>单票 {(risk.max_single_position_ratio * 100).toFixed(0)}%</span>
            <span>总仓 {(risk.max_total_position_ratio * 100).toFixed(0)}%</span>
            <span>日亏损 {(risk.daily_loss_limit * 100).toFixed(0)}%</span>
          </div>
          <div className="panelTitle subTitle"><h3>QMT 实时行情</h3><span>{qmtMarketStatusLabel(qmt.market_data.status)}</span></div>
          <div className="riskItems">
            <span>启用 {qmt.market_data.enabled ? "ON" : "OFF"}</span>
            <span>配置 {qmt.market_data.configured ? "完整" : "缺失"}</span>
            <span>连接 {qmt.market_data.connected ? "已连接" : "未连接"}</span>
            <span>系统 {qmt.environment.OS ?? "--"}</span>
            <span>xtquant {qmt.environment.XTQUANT ?? "--"}</span>
            <span>客户端 {qmt.environment.QMT_CLIENT_PATH ?? "--"}</span>
          </div>
          <p className="qmtEnvNote">{qmt.environment.OS_NOTE ?? "QMT 状态未读取"}</p>
          <div className="panelTitle subTitle"><h3>QMT 接入清单</h3><span>{qmtChecklist.filter((item) => item.ready).length}/{qmtChecklist.length}</span></div>
          <div className="qmtChecklist">
            {qmtChecklist.map((item) => (
              <div key={item.key} className={item.ready ? "ready" : "blocked"}>
                <strong>{item.label}</strong>
                <span>{item.ready ? "READY" : "WAIT"}</span>
                <small>{item.detail}</small>
              </div>
            ))}
          </div>
          <ManualStopButton enabled={risk.manual_stop} />
        </aside>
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

function normalizePeriod(value: string | undefined): string {
  const period = value?.toLowerCase();
  if (period && ["1m", "5m", "15m", "30m", "60m", "day", "week", "month", "year"].includes(period)) return period;
  return "day";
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
    .split(",")
    .map((item) => Number.parseInt(item.trim(), 10))
    .filter((item) => Number.isFinite(item) && item > 1 && item <= 250);
  const unique = [...new Set(windows)].slice(0, 5);
  return unique.length > 0 ? unique : [5, 10, 20];
}

function normalizeIndicators(value: string | undefined): string[] {
  const allowed = new Set(["ma", "boll", "macd", "volume"]);
  const rows = (value ?? "ma,volume")
    .split(",")
    .map((item) => item.trim().toLowerCase())
    .filter((item) => allowed.has(item));
  return [...new Set(rows)].length > 0 ? [...new Set(rows)] : ["ma", "volume"];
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

function providerBadges(row: DataProviderOption): string {
  const stability = row.stability === "high" ? "稳定" : "中等";
  const fit = row.realtime_fit === "primary" ? "实时主线" : row.realtime_fit === "backup" ? "备用" : "研究";
  const enabled = row.enabled ? "启用" : "关闭";
  const configured = row.configured ? "已配置" : "未配置";
  return `P${row.priority} / ${fit} / ${stability} / ${enabled} / ${configured}`;
}

function qmtMarketStatusLabel(value: string): string {
  if (value === "disabled") return "未启用";
  if (value === "not_connected") return "未连接";
  return value;
}

function signalStatusLabel(value: string | undefined): string {
  if (value === "executed") return "已执行";
  if (value === "risk_rejected") return "风控拒绝";
  return "未执行";
}

function signalStatusClass(value: string | undefined): string {
  if (value === "executed") return "executed";
  if (value === "risk_rejected") return "rejected";
  return "pending";
}
