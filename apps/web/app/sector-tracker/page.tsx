import { SectorTrackerControls } from "./SectorTrackerControls";
import { BoardRowsDragScroll, RemoveCustomSectorButton, SectorSearchResults } from "./SectorCatalogActions";
import { SectorLiveChart, SectorLiveMemberRows, SectorLiveProvider, SectorRealtimeAlerts } from "./SectorLive";
import { ManualStopButton } from "../components/ManualStopButton";
import { PaperAutoControl } from "../components/PaperAutoControl";
import { syncBarLimit } from "./syncBudget";

type CrossConfirmation = "trend" | "rebound" | "pullback" | "pending" | "failed";

type MaCrossDetail = {
  window: number;
  last_breakout_at?: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  last_breakout_confirmation?: "trend" | "rebound" | "pending" | "failed" | null;
  last_confirmed_breakout_at?: string | null;
  last_confirmed_breakout_price?: number | null;
  last_confirmed_breakout_confirmation?: "trend" | "rebound" | null;
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_breakdown_confirmation?: "trend" | "pullback" | "pending" | "failed" | null;
  last_confirmed_breakdown_at?: string | null;
  last_confirmed_breakdown_price?: number | null;
  last_confirmed_breakdown_confirmation?: "trend" | "pullback" | null;
  recent_breakouts?: MaCrossEventDetail[];
  recent_breakdowns?: MaCrossEventDetail[];
};

type MaCrossEventDetail = {
  at: string;
  price: number;
  confirmed: boolean;
  confirmation: CrossConfirmation;
};

type SectorRow = {
  code: string;
  name: string;
  kind: string;
  change_pct: number | null;
  status: "breakout" | "breakdown" | "above" | "near" | "below" | "missing";
  ready: boolean;
  bars: number;
  signal_now: boolean;
  breakdown_now: boolean;
  last_breakout_at: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  last_confirmed_breakout_at?: string | null;
  last_confirmed_breakout_price?: number | null;
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_confirmed_breakdown_at?: string | null;
  last_confirmed_breakdown_price?: number | null;
  last_cross_direction?: "breakout" | "breakdown" | null;
  last_cross_at?: string | null;
  last_cross_price?: number | null;
  last_breakout_mas?: number[];
  last_breakdown_mas?: number[];
  ma_crosses?: Record<string, MaCrossDetail>;
  ma_state?: "above_both" | "below_both" | "mixed" | "missing";
  latest_at?: string;
  latest_close?: number;
  short_ma?: number;
  long_ma?: number;
  distance_pct?: number;
  prestart?: boolean;
  leading_count?: number;
  editable?: boolean;
  source?: string;
  strength_rank?: number | null;
  strength_score?: number;
  ma_rank?: number | null;
  near_threshold_pct?: number;
  closest_ma_distance_pct?: number | null;
};

type ScanResponse = {
  total: number;
  cached: number;
  signals: number;
  breakdowns: number;
  rows: SectorRow[];
};

type SearchResponse = {
  query: string;
  rows: {
    added: boolean;
    change_pct: number | null;
    code: string;
    kind: string;
    name: string;
  }[];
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

type DetailResponse = {
  code: string;
  name: string;
  kind: string;
  bars: Bar[];
  prestart: boolean;
  leading_count: number;
  historical_leading_count: number;
  leader_lookback_bars: number;
  board_status?: SectorRow["status"];
  board_breakout_at?: string | null;
  board_return_since_breakout_pct?: number;
  board_source?: string;
  scanned_members: number;
  leaders: MemberRow[];
  historical_leaders: MemberRow[];
  members: MemberRow[];
};

type MemberRow = {
  symbol: string;
  code: string;
  name: string;
  latest?: number | null;
  change_pct?: number | null;
  volume?: number | null;
  bars: number;
  status: SectorRow["status"];
  distance_pct?: number | null;
  volume_ratio: number;
  relative_strength_pct: number;
  is_leading: boolean;
  lead_score: number;
  last_breakout_at?: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  last_confirmed_breakout_at?: string | null;
  last_confirmed_breakout_price?: number | null;
  signal_now: boolean;
  breakdown_now: boolean;
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_confirmed_breakdown_at?: string | null;
  last_confirmed_breakdown_price?: number | null;
  last_cross_direction?: "breakout" | "breakdown" | null;
  last_cross_at?: string | null;
  last_cross_price?: number | null;
  last_breakout_mas?: number[];
  last_breakdown_mas?: number[];
  ma_crosses?: Record<string, MaCrossDetail>;
  ma_state?: "above_both" | "below_both" | "mixed" | "missing";
  is_historical_leader: boolean;
  stock_breakout_at?: string | null;
  stock_breakout_price?: number | null;
  board_breakout_at?: string | null;
  lead_bars: number;
  breakout_volume_ratio: number;
  return_since_board_breakout_pct: number;
  board_return_since_breakout_pct: number;
  excess_return_pct: number;
  strength_rank?: number | null;
  strength_score?: number;
  ma_rank?: number | null;
  closest_ma_distance_pct?: number | null;
};

type PageProps = {
  searchParams?: Promise<{
    code?: string;
    kind?: string;
    long_ma?: string;
    name?: string;
    period?: string;
    q?: string;
    short_ma?: string;
    symbol?: string;
  }>;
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
  board_code: string;
  board_name: string;
  quantity: number;
  available_quantity: number;
  avg_cost: number;
  latest_price: number;
  cost_value: number;
  market_value: number;
  unrealized_pnl: number;
  pnl_rate: number;
  buy_time: string | null;
  sell_time: string | null;
  buy_reason: string;
  sell_reason: string;
};

type TradeReview = {
  id: string;
  symbol: string;
  name: string;
  board_code: string;
  board_name: string;
  status: "open" | "closed" | "unmatched_sell";
  quantity: number;
  buy_price: number | null;
  sell_price: number | null;
  buy_amount: number | null;
  sell_amount: number | null;
  buy_time: string | null;
  sell_time: string | null;
  holding_minutes: number | null;
  buy_reason: string | null;
  sell_reason: string | null;
  realized_pnl: number | null;
  return_rate: number | null;
};

type RiskStatus = {
  manual_stop: boolean;
};

type PaperPerformance = {
  closed_trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  average_return: number;
  realized_pnl: number;
};

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";
const periodLookbackBars: Record<string, number> = { "5m": 480, "15m": 160, "30m": 80, "60m": 40, day: 10, week: 10 };

async function fetchJson<T>(path: string, fallback: T, timeout = 5000): Promise<T> {
  try {
    const response = await fetch(`${apiBase}${path}`, { cache: "no-store", signal: AbortSignal.timeout(timeout) });
    return response.ok ? ((await response.json()) as T) : fallback;
  } catch {
    return fallback;
  }
}

export default async function SectorTrackerPage({ searchParams }: PageProps) {
  const params = await searchParams;
  const shortMa = numberParam(params?.short_ma, 77);
  const longMa = numberParam(params?.long_ma, 99);
  const period = periodParam(params?.period);
  const periodText = periodLabel(period);
  const chartBarLimit = syncBarLimit(period, longMa);
  const leaderLookbackBars = periodLookbackBars[period];
  const kind = "watchlist";
  const query = params?.q?.trim() ?? "";
  const scanPath = `/sector-tracker/scan?short_ma=${shortMa}&long_ma=${longMa}&kind=${encodeURIComponent(kind)}&q=${encodeURIComponent(query)}&limit=500&period=${period}`;
  const [scan, search] = await Promise.all([
    fetchJson<ScanResponse>(scanPath, { total: 0, cached: 0, signals: 0, breakdowns: 0, rows: [] }),
    query
      ? fetchJson<SearchResponse>(`/sector-tracker/search?q=${encodeURIComponent(query)}&limit=12`, { query, rows: [] }, 15000)
      : Promise.resolve({ query: "", rows: [] } as SearchResponse),
  ]);
  const requestedCode = params?.code?.toUpperCase();
  const selectedCode = scan.rows.some((row) => row.code === requestedCode)
    ? requestedCode ?? ""
    : scan.rows.find((row) => row.ready)?.code ?? scan.rows[0]?.code ?? "";
  const [detailRaw, account, positions, trades, risk, performance] = await Promise.all([
    selectedCode
      ? fetchJson<DetailResponse>(`/sector-tracker/detail/${encodeURIComponent(selectedCode)}?short_ma=${shortMa}&long_ma=${longMa}&period=${period}`, {
        code: selectedCode,
        name: selectedCode,
        kind,
        bars: [],
        prestart: false,
        leading_count: 0,
        historical_leading_count: 0,
        leader_lookback_bars: leaderLookbackBars,
        scanned_members: 0,
        leaders: [],
        historical_leaders: [],
        members: [],
      })
      : Promise.resolve({ code: "", name: "等待板块缓存", kind, bars: [], prestart: false, leading_count: 0, historical_leading_count: 0, leader_lookback_bars: leaderLookbackBars, scanned_members: 0, leaders: [], historical_leaders: [], members: [] }),
    fetchJson<Account>("/paper/account", { cash: 10000000, market_value: 0, total_assets: 10000000, unrealized_pnl: 0 }),
    fetchJson<Position[]>("/paper/positions", [], 15000),
    fetchJson<TradeReview[]>("/paper/auto/trades", []),
    fetchJson<RiskStatus>("/risk/status", { manual_stop: false }),
    fetchJson<PaperPerformance>("/paper/auto/performance", { closed_trades: 0, wins: 0, losses: 0, win_rate: 0, average_return: 0, realized_pnl: 0 }),
  ]);
  const detail: DetailResponse = {
    ...detailRaw,
    bars: detailRaw.bars ?? [],
    prestart: detailRaw.prestart ?? false,
    leading_count: detailRaw.leading_count ?? 0,
    historical_leading_count: detailRaw.historical_leading_count ?? 0,
    leader_lookback_bars: detailRaw.leader_lookback_bars ?? leaderLookbackBars,
    scanned_members: detailRaw.scanned_members ?? 0,
    leaders: detailRaw.leaders ?? [],
    historical_leaders: detailRaw.historical_leaders ?? [],
    members: detailRaw.members ?? [],
  };
  const selectedRow = scan.rows.find((row) => row.code === selectedCode);
  const requestedSymbol = params?.symbol?.toUpperCase();
  const selectedMember = detail.members.find((row) => row.symbol === requestedSymbol);
  const stockBars = selectedMember
    ? await fetchJson<Bar[]>(`/data/bars?symbol=${encodeURIComponent(selectedMember.symbol)}&period=${period}&limit=${chartBarLimit}`, [])
    : [];
  const chartSource = selectedMember ?? selectedRow;
  const chartBars = (selectedMember ? stockBars : detail.bars).slice(-chartBarLimit);
  const chartCode = selectedMember?.symbol ?? detail.code;
  const chartName = selectedMember?.name ?? detail.name;
  const markers = sectorCrossMarkers(chartSource, shortMa, longMa);
  return (
    <SectorLiveProvider code={selectedCode} longMa={longMa} period={period} shortMa={shortMa}>
    <main className="sectorWorkspaceShell">
      <header className="sectorWorkspaceHeader">
        <div className="sectorWorkspaceBrand">
          <h1>板块异动追踪</h1>
          <span>国联自选 · MA{shortMa}/{longMa} · 腾讯5秒轮询</span>
        </div>
        <div className="sectorWorkspaceCounters">
          <span>{scan.total} 个板块</span>
          <span className="upText">{scan.signals} 个向上</span>
          <span className="downText">{scan.breakdowns} 个向下</span>
          <span>{scan.cached}/{scan.total} 已缓存</span>
        </div>
      </header>

      <section className="sectorWorkspaceAutomation">
        <PaperAutoControl />
        <ManualStopButton enabled={risk.manual_stop} />
      </section>

      <SectorTrackerControls code={selectedCode} longMa={longMa} name={selectedMember?.name ?? ""} period={period} query={query} shortMa={shortMa} symbol={selectedMember?.symbol ?? ""} />
      {query && search.rows.length ? <SectorSearchResults longMa={longMa} period={period} rows={search.rows} shortMa={shortMa} /> : null}

      <section className="sectorTrackerGrid">
        <aside className="sectorWorkspacePanel sectorTrackerList">
          <div className="panelTitle">
            <h2>关注板块</h2>
            <span>{scan.total} 个</span>
          </div>
          {scan.rows.length ? (
            <BoardRowsDragScroll>
              {scan.rows.map((row) => (
                <div key={`${row.kind}-${row.code}`} className={`sectorBoardRow ${row.code === selectedCode ? "selected" : ""} ${row.prestart ? "prestart" : ""}`}>
                  <a href={sectorOpenHref(row.code, kind, shortMa, longMa, period, query)}>
                    <span><strong>{row.name}</strong><small>{row.ma_rank ? `MA排名#${row.ma_rank} · 强度${row.strength_score?.toFixed(1) ?? "--"}` : row.code}</small></span>
                    <span><b className={`sectorState ${row.prestart ? "prestart" : row.status}`}>{row.prestart ? "预启动" : statusLabel(row.status)}</b><small className={maDistanceClass(row.closest_ma_distance_pct)}>{row.ready ? `${maDistanceLabel(row.closest_ma_distance_pct)} · 阈${row.near_threshold_pct?.toFixed(2) ?? "--"}%` : "待缓存"}</small></span>
                  </a>
                  {row.editable ? <RemoveCustomSectorButton code={row.code} fallbackHref={sectorHref("", kind, shortMa, longMa, period, query)} name={row.name} /> : null}
                </div>
              ))}
            </BoardRowsDragScroll>
          ) : <div className="sectorEmpty">未读取到国联证券自选板块文件。</div>}
        </aside>

        <section className="sectorWorkspacePanel sectorTrackerChart" id="sector-chart">
          <div className="sectorChartContext">
            <div>
              <span>{selectedMember ? detail.name : "板块"}</span>
              <strong>{chartName}</strong>
              {selectedMember ? <a href={sectorHref(selectedCode, kind, shortMa, longMa, period, query)}>返回板块图</a> : null}
            </div>
            <div className="chartSignalSummary">
              {crossSummary(chartSource)}
            </div>
          </div>
          <SectorLiveChart
            bars={chartBars}
            boardSource={selectedMember ? undefined : detail.board_source}
            code={chartCode}
            longMa={longMa}
            markers={markers}
            name={chartName}
            period={period}
            shortMa={shortMa}
            stockSymbol={selectedMember?.symbol}
          />
        </section>

        <aside className="sectorWorkspacePanel sectorMembersRail">
          <div className="panelTitle">
            <h2>成分股状态</h2>
            <span>{detail.scanned_members}/{detail.members.length} 已扫描</span>
          </div>
          <div className="sectorMembersTable compactMembersTable">
            <table>
              <thead><tr><th>排名 / 股票</th><th>信号</th><th>距均线</th><th>涨跌</th><th>持仓</th></tr></thead>
              <tbody>
                <SectorLiveMemberRows code={selectedCode} members={detail.members} positions={positions} query={query} selectedSymbol={selectedMember?.symbol ?? ""} shortMa={shortMa} longMa={longMa} period={period} />
              </tbody>
            </table>
          </div>
        </aside>
      </section>

      <section className="sectorPaperDesk">
        <div className="sectorPaperMetrics">
          <span><small>总资产</small><strong>{money(account.total_assets)}</strong></span>
          <span><small>可用资金</small><strong>{money(account.cash)}</strong></span>
          <span><small>持仓市值</small><strong>{money(account.market_value)}</strong></span>
          <span><small>浮动盈亏</small><strong className={account.unrealized_pnl >= 0 ? "upText" : "downText"}>{money(account.unrealized_pnl)}</strong></span>
          <span><small>交易胜率</small><strong>{(performance.win_rate * 100).toFixed(1)}% · {performance.closed_trades}笔</strong></span>
          <span><small>已实现盈亏</small><strong className={performance.realized_pnl >= 0 ? "upText" : "downText"}>{money(performance.realized_pnl)}</strong></span>
        </div>
        <div className="sectorPaperPositions">
          <div className="sectorPaperSectionTitle"><strong>当前持仓</strong><small>{positions.length}只 · 单股目标10万元</small></div>
          {positions.length ? <div className="sectorPaperTableWrap"><table><thead><tr><th>股票</th><th>持仓/可用</th><th>成本价</th><th>现价</th><th>成本金额</th><th>市值</th><th>浮动盈亏</th><th>盈亏率</th><th>买入时间</th><th>买入理由</th><th>卖出时间</th><th>卖出理由</th></tr></thead><tbody>{positions.map((row) => <tr key={row.symbol}><td><a className="paperStockLink" href={stockChartHref(row.board_code || selectedCode, row.symbol, kind, shortMa, longMa, period, query)}><b>{stockName(row.name, row.symbol)}</b><small>{row.symbol} · 查看K线</small></a></td><td>{row.quantity}/{row.available_quantity}股</td><td>{price(row.avg_cost)}</td><td>{price(row.latest_price)}</td><td>{money(row.cost_value)}</td><td>{money(row.market_value)}</td><td className={row.unrealized_pnl >= 0 ? "upText" : "downText"}>{money(row.unrealized_pnl)}</td><td className={row.pnl_rate >= 0 ? "upText" : "downText"}>{signed(row.pnl_rate * 100)}</td><td>{exactEventTime(row.buy_time)}</td><td className="paperReasonCell">{row.buy_reason}</td><td>{exactEventTime(row.sell_time)}</td><td className="paperReasonCell">{row.sell_reason}</td></tr>)}</tbody></table></div> : <small>暂无持仓</small>}
        </div>
        <div className="sectorPaperFills">
          <div className="sectorPaperSectionTitle"><strong>自动交易复盘</strong><small>全部{trades.length}笔 · 买卖配对</small></div>
          {trades.length ? <div className="sectorPaperTableWrap"><table><thead><tr><th>状态</th><th>股票</th><th>数量</th><th>买入价</th><th>卖出价</th><th>买入时间</th><th>卖出时间</th><th>持有</th><th>已实现盈亏</th><th>收益率</th><th>买入理由</th><th>卖出理由</th></tr></thead><tbody>{trades.map((row) => <tr key={row.id}><td><b className={tradeStatusClass(row)}>{tradeStatus(row.status)}</b></td><td><a className="paperStockLink" href={stockChartHref(row.board_code || selectedCode, row.symbol, kind, shortMa, longMa, period, query)}><b>{stockName(row.name, row.symbol)}</b><small>{row.symbol} · 查看K线</small></a></td><td>{row.quantity}股</td><td>{price(row.buy_price)}</td><td>{price(row.sell_price)}</td><td>{exactEventTime(row.buy_time)}</td><td>{exactEventTime(row.sell_time)}</td><td>{holdingTime(row.holding_minutes)}</td><td className={pnlClass(row.realized_pnl)}>{row.realized_pnl == null ? "--" : money(row.realized_pnl)}</td><td className={pnlClass(row.return_rate)}>{row.return_rate == null ? "--" : signed(row.return_rate * 100)}</td><td className="paperReasonCell">{row.buy_reason ?? "--"}</td><td className="paperReasonCell">{row.sell_reason ?? "--"}</td></tr>)}</tbody></table></div> : <small>等待自动交易成交</small>}
        </div>
      </section>

      <SectorRealtimeAlerts
        longMa={longMa}
        period={period}
        positionBoards={Object.fromEntries(positions.map((row) => [row.symbol, row.board_code]))}
        shortMa={shortMa}
      />
    </main>
    </SectorLiveProvider>
  );
}

function numberParam(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 2 && parsed <= 500 ? parsed : fallback;
}

function periodParam(value: string | undefined): string {
  return ["5m", "15m", "30m", "60m", "day", "week"].includes(value ?? "") ? value! : "15m";
}

function periodLabel(period: string): string {
  return period === "day" ? "日线" : period === "week" ? "周线" : period.replace("m", "分钟");
}

function statusLabel(status: SectorRow["status"]): string {
  return { breakout: "双线上确认", breakdown: "双线下确认", above: "双线上", near: "临近", below: "双线下", missing: "待缓存" }[status];
}

function signed(value: number | null | undefined): string {
  if (value == null) return "--";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

function stockName(name: string | null | undefined, symbol: string): string {
  const cleanName = name?.trim();
  return cleanName && cleanName !== symbol && cleanName !== symbol.split(".")[0] ? cleanName : "名称待同步";
}

function maDistanceLabel(value: number | null | undefined): string {
  if (value == null) return "距MA --";
  return `${value >= 0 ? "高于MA" : "低于MA"} ${signed(value)}`;
}

function maDistanceClass(value: number | null | undefined): string {
  if (value == null) return "mutedText";
  return value >= 0 ? "upText" : "downText";
}

function crossSummary(row: SectorRow | MemberRow | undefined) {
  return (
    <span className="crossPairSummary">
      <small className="breakout"><b>最近确认突破</b><time>{exactEventTime(row?.last_confirmed_breakout_at)}</time><em>{price(row?.last_confirmed_breakout_price)}</em></small>
      <small className="breakdown"><b>最近确认跌破</b><time>{exactEventTime(row?.last_confirmed_breakdown_at)}</time><em>{price(row?.last_confirmed_breakdown_price)}</em></small>
    </span>
  );
}

function exactEventTime(time: string | null | undefined): string {
  return time ? time.slice(0, 16).replace("T", " ") : "--";
}

function tradeStatus(status: TradeReview["status"]): string {
  return status === "closed" ? "已平仓" : status === "open" ? "持仓中" : "卖出待核对";
}

function tradeStatusClass(row: TradeReview): string {
  if (row.status === "open") return "paperTradeStatusOpen";
  if (row.status === "unmatched_sell") return "paperTradeStatusWarning";
  return Number(row.realized_pnl) >= 0 ? "upText" : "downText";
}

function holdingTime(minutes: number | null): string {
  if (minutes == null) return "--";
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor((minutes % 1440) / 60);
  return days > 0 ? `${days}天${hours}小时` : `${hours}小时${minutes % 60}分`;
}

function pnlClass(value: number | null): string {
  if (value == null) return "mutedText";
  return value >= 0 ? "upText" : "downText";
}

function sectorCrossMarkers(row: SectorRow | MemberRow | undefined, shortMa: number, longMa: number) {
  if (!row) return [];
  const markers: { time: string; side: "buy" | "sell"; text: string; detail: string; kind: "ma_cross"; maWindow?: number }[] = [];
  const levelCrosses = Object.values(row.ma_crosses ?? {}).sort((left, right) => left.window - right.window);
  const hasRecentHistory = levelCrosses.some((level) => level.recent_breakouts?.length || level.recent_breakdowns?.length);
  if (hasRecentHistory) {
    for (const level of levelCrosses) {
      for (const event of level.recent_breakouts ?? []) markers.push({
        time: event.at,
        side: "buy",
        kind: "ma_cross",
        maWindow: level.window,
        text: "向上",
        detail: `板块${upConfirmationLabel(event.confirmation)} MA${level.window} · 价格 ${price(event.price)}`,
      });
      for (const event of level.recent_breakdowns ?? []) markers.push({
        time: event.at,
        side: "sell",
        kind: "ma_cross",
        maWindow: level.window,
        text: "向下",
        detail: `板块${downConfirmationLabel(event.confirmation)} MA${level.window} · 价格 ${price(event.price)}`,
      });
    }
    return latestSectorMarkers(markers);
  }
  for (const level of levelCrosses) {
    if (level.last_confirmed_breakout_at) markers.push({
      time: level.last_confirmed_breakout_at,
      side: "buy",
      kind: "ma_cross",
      maWindow: level.window,
      text: `突破${level.window}`,
      detail: `板块${upConfirmationLabel(level.last_confirmed_breakout_confirmation)} MA${level.window} · 价格 ${price(level.last_confirmed_breakout_price)}`,
    });
    if (level.last_confirmed_breakdown_at) markers.push({
      time: level.last_confirmed_breakdown_at,
      side: "sell",
      kind: "ma_cross",
      maWindow: level.window,
      text: `跌破${level.window}`,
      detail: `板块${downConfirmationLabel(level.last_confirmed_breakdown_confirmation)} MA${level.window} · 价格 ${price(level.last_confirmed_breakdown_price)}`,
    });
    if (level.last_breakout_at && level.last_breakout_confirmed === false) markers.push({
      time: level.last_breakout_at,
      side: "buy",
      kind: "ma_cross",
      maWindow: level.window,
      text: `${level.last_breakout_confirmation === "failed" ? "反抽失败" : "上穿"}${level.window}`,
      detail: `板块${upConfirmationLabel(level.last_breakout_confirmation)} MA${level.window} · 价格 ${price(level.last_breakout_price)}`,
    });
    if (level.last_breakdown_at && level.last_breakdown_confirmed === false) markers.push({
      time: level.last_breakdown_at,
      side: "sell",
      kind: "ma_cross",
      maWindow: level.window,
      text: `跌破${level.window}`,
      detail: `板块${downConfirmationLabel(level.last_breakdown_confirmation)} MA${level.window} · 价格 ${price(level.last_breakdown_price)}`,
    });
  }
  if (levelCrosses.length > 0) return latestSectorMarkers(markers);
  if (row.last_breakout_at) {
    markers.push({
      time: row.last_breakout_at,
      side: "buy",
      kind: "ma_cross",
      text: "进入双线上",
      detail: `板块进入 MA${shortMa}/${longMa} 双线上 · 价格 ${price(row.last_breakout_price)}`,
    });
  }
  if (row.last_breakdown_at) {
    markers.push({
      time: row.last_breakdown_at,
      side: "sell",
      kind: "ma_cross",
      text: "进入双线下",
      detail: `板块进入 MA${shortMa}/${longMa} 双线下 · 价格 ${price(row.last_breakdown_price)}`,
    });
  }
  return latestSectorMarkers(markers);
}

function money(value: number): string {
  return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function latestSectorMarkers(markers: { time: string; side: "buy" | "sell"; text: string; detail: string; kind: "ma_cross"; maWindow?: number }[]) {
  return (["buy", "sell"] as const).flatMap((side) => {
    const candidates = markers.filter((marker) => marker.side === side);
    if (!candidates.length) return [];
    const times = [...new Set(candidates.map((marker) => marker.time))].sort((left, right) => right.localeCompare(left)).slice(0, 2);
    return times.map((time, index) => {
      const matches = candidates.filter((marker) => marker.time === time);
      return {
        ...matches[0],
        maWindow: matches.length === 1 ? matches[0].maWindow : undefined,
        text: `${side === "buy" ? "向上" : "向下"}${index + 1}`,
        detail: matches.map((marker) => marker.detail).join("；"),
      };
    });
  });
}

function upConfirmationLabel(value: CrossConfirmation | null | undefined): string {
  return value === "rebound" ? "反抽确认·站上" : value === "failed" ? "反抽失败·后续跌破" : value === "pending" ? "向上穿越·反抽未确认" : "向上突破";
}

function downConfirmationLabel(value: CrossConfirmation | null | undefined): string {
  return value === "pullback" ? "跌破确认·站到线下" : value === "failed" ? "回踩失败·后续重回线上" : value === "pending" ? "向下穿越·回踩未确认" : "向下跌破";
}

function price(value: number | null | undefined): string {
  return value == null ? "--" : value.toFixed(2);
}

function sectorHref(code: string, kind: string, shortMa: number, longMa: number, period: string, query: string): string {
  const params = new URLSearchParams({ code, kind, short_ma: String(shortMa), long_ma: String(longMa), period });
  if (query) params.set("q", query);
  return `/sector-tracker?${params.toString()}`;
}

function stockChartHref(code: string, symbol: string, kind: string, shortMa: number, longMa: number, period: string, query: string): string {
  const params = new URLSearchParams({ code, kind, short_ma: String(shortMa), long_ma: String(longMa), period, symbol });
  if (query) params.set("q", query);
  return `/sector-tracker?${params.toString()}#sector-chart`;
}

function sectorOpenHref(code: string, kind: string, shortMa: number, longMa: number, period: string, query: string): string {
  const target = sectorHref(code, kind, shortMa, longMa, period, query);
  const params = new URLSearchParams({ code, target });
  return `/api/sector-tracker/open?${params.toString()}`;
}
