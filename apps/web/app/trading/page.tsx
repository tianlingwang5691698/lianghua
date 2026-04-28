import { ExecuteSignalButton } from "../components/ExecuteSignalButton";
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
  searchParams?: Promise<{ symbol?: string; period?: string; ma?: string }>;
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
  const bars = await fetchJson<Bar[]>(`/data/bars?symbol=${activeSymbol}&period=${activePeriod}&limit=160`, []);
  const strategySignals = await fetchJson<StrategySignal[]>(
    `/signals/status?symbol=${activeSymbol}&period=${activePeriod}&limit=160&strategy=moving_average_cross`,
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
            <span>指数 / 板块 / 个股</span>
          </div>
          <SymbolSearchForm symbol={activeSymbol} />
          <div className="marketMonitorGroups">
            {marketMonitor.map((group) => (
              <div key={group.id} className="marketGroup">
                <div className="marketGroupHeader"><strong>{group.name}</strong><span>{group.mode === "index" ? "INDEX" : "SECTOR"}</span></div>
                <div className="watchlist">
                  {group.symbols.map((row) => (
                    <a key={row.symbol} className={row.symbol === activeSymbol ? "active" : ""} href={`/trading?symbol=${encodeURIComponent(row.symbol)}`}>
                      <strong>{row.symbol}</strong><em>{row.name}</em><small>{row.source}</small>
                    </a>
                  ))}
                </div>
              </div>
            ))}
            {marketMonitor.length === 0 && <span>暂无市场监控分组</span>}
          </div>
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
          <div className="periodTabs">
            {["1m", "5m", "15m", "30m", "60m", "day", "week", "month", "year"].map((period) => (
              <a
                key={period}
                className={period === activePeriod ? "active" : ""}
                href={`/trading?symbol=${encodeURIComponent(activeSymbol)}&period=${period}&ma=${encodeURIComponent(maQuery)}`}
              >
                {periodLabel(period)}
              </a>
            ))}
          </div>
          <form className="maSettings" action="/trading">
            <input type="hidden" name="symbol" value={activeSymbol} />
            <input type="hidden" name="period" value={activePeriod} />
            <label>均线<input name="ma" defaultValue={maQuery} /></label>
            <button type="submit">应用</button>
          </form>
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
            {bars.length > 0 ? <TradingChart bars={bars} markers={signalMarkers} maWindows={maWindows} /> : <div className="emptyChart">暂无K线数据</div>}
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

      <section className="terminalSplit proBlotter">
        <section className="terminalPanel">
          <div className="panelTitle"><h2>持仓</h2><span>{positions.length} POS</span></div>
          <table>
            <thead><tr><th>代码</th><th>名称</th><th>持仓</th><th>可用</th><th>成本</th><th>最新</th><th>市值</th><th>浮盈亏</th><th>盈亏率</th></tr></thead>
            <tbody>
              {positions.map((row) => (
                <tr key={row.symbol}>
                  <td>{row.symbol}</td><td>{row.name}</td><td>{row.quantity}</td><td>{row.available_quantity}</td><td>{money(row.avg_cost)}</td><td>{money(row.latest_price)}</td>
                  <td>{money(row.market_value)}</td><td className={row.unrealized_pnl >= 0 ? "upText" : "downText"}>{money(row.unrealized_pnl)}</td>
                  <td className={row.pnl_rate >= 0 ? "upText" : "downText"}>{signedPercent(row.pnl_rate)}</td>
                </tr>
              ))}
              {positions.length === 0 && <tr><td colSpan={9}>暂无持仓</td></tr>}
            </tbody>
          </table>
        </section>

        <section className="terminalPanel">
          <div className="panelTitle"><h2>委托</h2><span>{orders.length} ORDERS</span></div>
          <table>
            <thead><tr><th>ID</th><th>代码</th><th>方向</th><th>数量</th><th>价格</th><th>来源</th><th>状态</th><th>原因</th></tr></thead>
            <tbody>
              {orders.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td><td>{row.symbol}</td><td>{row.side}</td><td>{row.quantity}</td><td>{row.price === null ? "--" : money(row.price)}</td>
                  <td>{row.source}</td><td><span className="tableBadge">{row.status}</span></td><td>{row.reason ?? "--"}</td>
                </tr>
              ))}
              {orders.length === 0 && <tr><td colSpan={8}>暂无订单</td></tr>}
            </tbody>
          </table>
        </section>

        <section className="terminalPanel">
          <div className="panelTitle"><h2>成交</h2><span>{fills.length} FILLS</span></div>
          <table>
            <thead><tr><th>ID</th><th>订单</th><th>代码</th><th>方向</th><th>数量</th><th>价格</th><th>金额</th><th>时间</th></tr></thead>
            <tbody>
              {fills.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td><td>{row.order_id ?? "--"}</td><td>{row.symbol}</td><td>{row.side}</td><td>{row.quantity}</td>
                  <td>{money(row.price)}</td><td>{money(row.amount)}</td><td>{formatTime(row.created_at)}</td>
                </tr>
              ))}
              {fills.length === 0 && <tr><td colSpan={8}>暂无成交</td></tr>}
            </tbody>
          </table>
        </section>
      </section>

      <section className="terminalSplit proBlotter">
        <section className="terminalPanel timelinePanel">
          <div className="panelTitle"><h2>清仓历史</h2><span>{closedPositions.length} CLOSED</span></div>
          <table>
            <thead><tr><th>代码</th><th>名称</th><th>最终持仓</th><th>成本</th><th>最新</th><th>状态</th></tr></thead>
            <tbody>
              {closedPositions.map((row) => (
                <tr key={row.symbol}><td>{row.symbol}</td><td>{row.name}</td><td>{row.quantity}</td><td>{money(row.avg_cost)}</td><td>{money(row.latest_price)}</td><td><span className="tableBadge">已清仓</span></td></tr>
              ))}
              {closedPositions.length === 0 && <tr><td colSpan={6}>暂无清仓记录</td></tr>}
            </tbody>
          </table>
        </section>
      </section>

      <section className="terminalSplit proBlotter">
        <section className="terminalPanel timelinePanel">
          <div className="panelTitle"><h2>执行日志流</h2><span>{timeline.length} EVENTS</span></div>
          <div className="timelineList">
            {timeline.map((event) => (
              <div key={event.id} className={`timelineItem ${timelineClass(event.type, event.status)}`}>
                <span>{timelineLabel(event.type)}</span>
                <strong>{event.title}</strong>
                <em>{event.detail ?? "--"}</em>
                <small>{formatTime(event.created_at)}</small>
              </div>
            ))}
            {timeline.length === 0 && <span className="signalEmpty">暂无执行日志</span>}
          </div>
        </section>

        <div className="panelTitle"><h2>历史K线</h2><span>{activeSymbol}</span></div>
        <table>
          <thead><tr><th>日期</th><th>开</th><th>高</th><th>低</th><th>收</th><th>量</th></tr></thead>
          <tbody>
            {bars.slice(-8).reverse().map((row) => (
              <tr key={row.trade_date}>
                <td>{row.trade_date}</td><td>{money(row.open)}</td><td>{money(row.high)}</td><td>{money(row.low)}</td>
                <td className={row.close >= row.open ? "upText" : "downText"}>{money(row.close)}</td><td>{row.volume}</td>
              </tr>
            ))}
            {bars.length === 0 && <tr><td colSpan={6}>暂无K线数据</td></tr>}
          </tbody>
        </table>

        <section className="terminalPanel">
          <div className="panelTitle"><h2>策略运行</h2><span>{report.summary.run_count} RUNS</span></div>
          <table>
            <thead><tr><th>ID</th><th>策略</th><th>标的</th><th>收益率</th><th>成功/拒单</th><th>评估</th></tr></thead>
            <tbody>
              {runs.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td><td>{row.strategy}</td><td>{row.symbol}</td>
                  <td className={row.return_rate >= 0 ? "upText" : "downText"}>{(row.return_rate * 100).toFixed(2)}%</td>
                  <td>{row.filled_order_count}/{row.rejected_order_count}</td><td><span className="tableBadge">{row.evaluation_status}</span></td>
                </tr>
              ))}
              {runs.length === 0 && <tr><td colSpan={6}>暂无运行记录</td></tr>}
            </tbody>
          </table>
        </section>
      </section>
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

function timelineLabel(value: string): string {
  return {
    signal: "信号",
    risk: "风控",
    order: "委托",
    fill: "成交",
    audit: "审计",
  }[value] ?? value;
}

function timelineClass(type: string, status: string): string {
  if (type === "risk" || status === "rejected") return "rejected";
  if (type === "fill" || status === "filled") return "filled";
  if (type === "order") return "order";
  return "info";
}

function formatTime(value: string | null): string {
  if (!value) return "--";
  return value.replace("T", " ").slice(0, 19);
}
