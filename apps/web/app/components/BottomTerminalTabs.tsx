"use client";

import { useRouter, useSearchParams } from "next/navigation";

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

type Bar = {
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  amount?: number | null;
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

type BottomTerminalTabsProps = {
  activeSymbol: string;
  positions: Position[];
  closedPositions: Position[];
  orders: Order[];
  fills: Fill[];
  timeline: TimelineEvent[];
  bars: Bar[];
  runs: PaperRun[];
};

const tabs = ["持仓", "委托", "成交", "清仓", "日志", "K线", "运行"] as const;
const tabQuery: Record<(typeof tabs)[number], string> = {
  持仓: "positions",
  委托: "orders",
  成交: "fills",
  清仓: "closed",
  日志: "logs",
  K线: "bars",
  运行: "runs",
};
const timelineFilters = ["全部", "行情", "风控", "委托", "成交", "审计"] as const;
const timelineFilterType: Record<(typeof timelineFilters)[number], string | null> = {
  全部: null,
  行情: "market",
  风控: "risk",
  委托: "order",
  成交: "fill",
  审计: "audit",
};
const timelineTypeFilter: Record<string, (typeof timelineFilters)[number]> = {
  market: "行情",
  risk: "风控",
  order: "委托",
  fill: "成交",
  audit: "审计",
};

export function BottomTerminalTabs(props: BottomTerminalTabsProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeTab = tabFromQuery(searchParams.get("bottom"));
  const filter = searchParams.get("blotter_q") ?? "";
  const timelineFilter = timelineFilterFromQuery(searchParams.get("log_type"));
  const normalizedFilter = filter.trim().toLowerCase();
  const timelineRows = filterTimeline(filterRows(props.timeline, normalizedFilter), timelineFilter);

  function selectTab(tab: (typeof tabs)[number]) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", props.activeSymbol);
    params.set("bottom", tabQuery[tab]);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function updateFilter(value: string) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", props.activeSymbol);
    if (value.trim()) params.set("blotter_q", value);
    else params.delete("blotter_q");
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function selectTimelineFilter(nextFilter: (typeof timelineFilters)[number]) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", props.activeSymbol);
    params.set("bottom", "logs");
    const type = timelineFilterType[nextFilter];
    if (type) params.set("log_type", type);
    else params.delete("log_type");
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  return (
    <section className="terminalPanel bottomTerminal">
      <div className="bottomTerminalHead">
        <div className="bottomTabs">
          {tabs.map((tab) => (
            <button key={tab} type="button" className={tab === activeTab ? "active" : ""} onClick={() => selectTab(tab)}>
              {tab}<span>{tabCount(tab, props)}</span>
            </button>
          ))}
        </div>
        <div className="bottomFilters">
          <label className="blotterFilter">过滤<input value={filter} onChange={(event) => updateFilter(event.target.value)} placeholder="代码 / 状态 / 方向" /></label>
          {activeTab === "日志" && (
            <div className="timelineFilters">
              {timelineFilters.map((item) => (
                <button key={item} type="button" className={item === timelineFilter ? "active" : ""} onClick={() => selectTimelineFilter(item)}>
                  {item}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="bottomTerminalBody">
        {activeTab === "持仓" && <PositionsTable rows={filterRows(props.positions, normalizedFilter)} />}
        {activeTab === "委托" && <OrdersTable rows={filterRows(props.orders, normalizedFilter)} />}
        {activeTab === "成交" && <FillsTable rows={filterRows(props.fills, normalizedFilter)} />}
        {activeTab === "清仓" && <ClosedTable rows={filterRows(props.closedPositions, normalizedFilter)} />}
        {activeTab === "日志" && <TimelineList rows={timelineRows} />}
        {activeTab === "K线" && <BarsTable symbol={props.activeSymbol} rows={props.bars} />}
        {activeTab === "运行" && <RunsTable rows={filterRows(props.runs, normalizedFilter)} />}
      </div>
    </section>
  );
}

function tabFromQuery(value: string | null): (typeof tabs)[number] {
  if (value === "orders") return "委托";
  if (value === "fills") return "成交";
  if (value === "closed") return "清仓";
  if (value === "logs") return "日志";
  if (value === "bars") return "K线";
  if (value === "runs") return "运行";
  return "持仓";
}

function timelineFilterFromQuery(value: string | null): (typeof timelineFilters)[number] {
  if (!value) return "全部";
  return timelineTypeFilter[value] ?? "全部";
}

function PositionsTable({ rows }: { rows: Position[] }) {
  return (
    <table>
      <thead><tr><th>代码</th><th>名称</th><th>持仓</th><th>可用</th><th>成本</th><th>最新</th><th>市值</th><th>浮盈亏</th><th>盈亏率</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.symbol}>
            <td>{row.symbol}</td><td>{row.name}</td><td className="numCell">{row.quantity}</td><td className="numCell">{row.available_quantity}</td><td className="numCell">{money(row.avg_cost)}</td><td className="numCell">{money(row.latest_price)}</td>
            <td className="numCell">{money(row.market_value)}</td><td className={row.unrealized_pnl >= 0 ? "upText numCell" : "downText numCell"}>{money(row.unrealized_pnl)}</td>
            <td className={row.pnl_rate >= 0 ? "upText" : "downText"}>{signedPercent(row.pnl_rate)}</td>
          </tr>
        ))}
        {rows.length === 0 && <tr><td colSpan={9}>暂无持仓</td></tr>}
      </tbody>
    </table>
  );
}

function OrdersTable({ rows }: { rows: Order[] }) {
  return (
    <table>
      <thead><tr><th>ID</th><th>代码</th><th>方向</th><th>数量</th><th>价格</th><th>来源</th><th>状态</th><th>原因</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id}>
            <td>{row.id}</td><td>{row.symbol}</td><td><span className={`sideBadge ${row.side}`}>{row.side}</span></td><td className="numCell">{row.quantity}</td><td className="numCell">{row.price === null ? "--" : money(row.price)}</td>
            <td>{row.source}</td><td><span className={`tableBadge ${statusClass(row.status)}`}>{row.status}</span></td><td>{row.reason ?? "--"}</td>
          </tr>
        ))}
        {rows.length === 0 && <tr><td colSpan={8}>暂无订单</td></tr>}
      </tbody>
    </table>
  );
}

function FillsTable({ rows }: { rows: Fill[] }) {
  return (
    <table>
      <thead><tr><th>ID</th><th>订单</th><th>代码</th><th>方向</th><th>数量</th><th>价格</th><th>金额</th><th>时间</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id}>
            <td>{row.id}</td><td>{row.order_id ?? "--"}</td><td>{row.symbol}</td><td><span className={`sideBadge ${row.side}`}>{row.side}</span></td><td className="numCell">{row.quantity}</td>
            <td className="numCell">{money(row.price)}</td><td className="numCell">{money(row.amount)}</td><td>{formatTime(row.created_at)}</td>
          </tr>
        ))}
        {rows.length === 0 && <tr><td colSpan={8}>暂无成交</td></tr>}
      </tbody>
    </table>
  );
}

function ClosedTable({ rows }: { rows: Position[] }) {
  return (
    <table>
      <thead><tr><th>代码</th><th>名称</th><th>最终持仓</th><th>成本</th><th>最新</th><th>状态</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.symbol}><td>{row.symbol}</td><td>{row.name}</td><td className="numCell">{row.quantity}</td><td className="numCell">{money(row.avg_cost)}</td><td className="numCell">{money(row.latest_price)}</td><td><span className="tableBadge filled">已清仓</span></td></tr>
        ))}
        {rows.length === 0 && <tr><td colSpan={6}>暂无清仓记录</td></tr>}
      </tbody>
    </table>
  );
}

function TimelineList({ rows }: { rows: TimelineEvent[] }) {
  return (
    <div className="timelineList">
      <div className="tableMeta">
        <span>{rows.length} EVENTS</span>
        <span>当前过滤结果</span>
        <button type="button" onClick={() => exportTimelineCsv(rows)}>导出 CSV</button>
      </div>
      {rows.map((event) => (
        <div key={event.id} className={`timelineItem ${timelineClass(event.type, event.status)}`}>
          <span>{timelineLabel(event.type)}</span>
          <strong>{event.title}</strong>
          <em>{event.detail ?? "--"}</em>
          <small>{formatTime(event.created_at)}</small>
        </div>
      ))}
      {rows.length === 0 && <span className="signalEmpty">暂无执行日志</span>}
    </div>
  );
}

function BarsTable({ symbol, rows }: { symbol: string; rows: Bar[] }) {
  const reversed = rows.map((row, index) => ({ row, previous: rows[index - 1] })).reverse();

  return (
    <div className="klineTableWrap">
      <div className="tableMeta">
        <span>{symbol}</span><span>{rows.length} BARS</span><span>按日期倒序</span>
        <button type="button" onClick={() => exportBarsCsv(symbol, rows)}>导出 CSV</button>
      </div>
      <table>
        <thead><tr><th>日期</th><th>开</th><th>高</th><th>低</th><th>收</th><th>涨跌额</th><th>涨跌幅</th><th>振幅</th><th>量</th><th>额</th></tr></thead>
        <tbody>
          {reversed.map(({ row, previous }) => {
            const delta = previous ? row.close - previous.close : 0;
            const change = previous && previous.close ? delta / previous.close : 0;
            const amplitude = previous && previous.close ? (row.high - row.low) / previous.close : 0;
            return (
              <tr key={row.trade_date}>
                <td>{row.trade_date}</td><td className="numCell">{money(row.open)}</td><td className="numCell">{money(row.high)}</td><td className="numCell">{money(row.low)}</td>
                <td className={row.close >= row.open ? "upText numCell" : "downText numCell"}>{money(row.close)}</td>
                <td className={delta >= 0 ? "upText numCell" : "downText numCell"}>{signedAmount(delta)}</td>
                <td className={change >= 0 ? "upText numCell" : "downText numCell"}>{signedPercent(change)}</td>
                <td className="numCell">{signedPercent(amplitude).replace("+", "")}</td>
                <td className="numCell">{compactNumber(row.volume)}</td>
                <td className="numCell">{compactNumber(row.amount ?? row.volume * row.close)}</td>
              </tr>
            );
          })}
          {rows.length === 0 && <tr><td colSpan={10}>暂无K线数据</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

function RunsTable({ rows }: { rows: PaperRun[] }) {
  return (
    <table>
      <thead><tr><th>ID</th><th>策略</th><th>标的</th><th>收益率</th><th>成功/拒单</th><th>评估</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id}>
            <td>{row.id}</td><td>{row.strategy}</td><td>{row.symbol}</td>
            <td className={row.return_rate >= 0 ? "upText numCell" : "downText numCell"}>{(row.return_rate * 100).toFixed(2)}%</td>
            <td className="numCell">{row.filled_order_count}/{row.rejected_order_count}</td><td><span className={`tableBadge ${statusClass(row.evaluation_status)}`}>{row.evaluation_status}</span></td>
          </tr>
        ))}
        {rows.length === 0 && <tr><td colSpan={6}>暂无运行记录</td></tr>}
      </tbody>
    </table>
  );
}

function tabCount(tab: (typeof tabs)[number], props: BottomTerminalTabsProps) {
  return {
    持仓: props.positions.length,
    委托: props.orders.length,
    成交: props.fills.length,
    清仓: props.closedPositions.length,
    日志: props.timeline.length,
    K线: props.bars.length,
    运行: props.runs.length,
  }[tab];
}

function filterRows<T>(rows: T[], filter: string): T[] {
  if (!filter) return rows;
  return rows.filter((row) => JSON.stringify(row).toLowerCase().includes(filter));
}

function filterTimeline(rows: TimelineEvent[], filter: (typeof timelineFilters)[number]): TimelineEvent[] {
  const type = timelineFilterType[filter];
  return type === null ? rows : rows.filter((row) => row.type === type);
}

function money(value: number): string {
  return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function signedPercent(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function signedAmount(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${money(value)}`;
}

function compactNumber(value: number): string {
  if (value >= 100000000) return `${(value / 100000000).toFixed(2)}亿`;
  if (value >= 10000) return `${(value / 10000).toFixed(2)}万`;
  return value.toLocaleString("zh-CN");
}

function exportBarsCsv(symbol: string, rows: Bar[]) {
  const header = ["symbol", "trade_date", "open", "high", "low", "close", "volume", "amount"];
  const body = rows.map((row) => [symbol, row.trade_date, row.open, row.high, row.low, row.close, row.volume, row.amount ?? ""].join(","));
  const blob = new Blob([[header.join(","), ...body].join("\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${symbol.replace(".", "_")}_kline.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

function exportTimelineCsv(rows: TimelineEvent[]) {
  const header = ["id", "type", "label", "title", "detail", "status", "created_at"];
  const body = rows.map((row) => [
    row.id,
    row.type,
    timelineLabel(row.type),
    row.title,
    row.detail ?? "",
    row.status,
    row.created_at ?? "",
  ].map(csvCell).join(","));
  downloadCsv("timeline_filtered.csv", [header.join(","), ...body].join("\n"));
}

function downloadCsv(filename: string, content: string) {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function csvCell(value: string): string {
  const escaped = value.replaceAll('"', '""');
  return /[",\n]/.test(escaped) ? `"${escaped}"` : escaped;
}

function formatTime(value: string | null): string {
  if (!value) return "--";
  return value.replace("T", " ").slice(0, 19);
}

function timelineLabel(value: string): string {
  return { signal: "信号", risk: "风控", order: "委托", fill: "成交", market: "行情", audit: "审计" }[value] ?? value;
}

function timelineClass(type: string, status: string): string {
  if (type === "risk" || status === "rejected") return "rejected";
  if (type === "fill" || status === "filled") return "filled";
  if (type === "order") return "order";
  if (type === "market") return "market";
  return "info";
}

function statusClass(value: string): string {
  if (["filled", "pass", "已清仓"].includes(value)) return "filled";
  if (["rejected", "fail"].includes(value)) return "rejected";
  if (["new", "pending"].includes(value)) return "pending";
  return "";
}
