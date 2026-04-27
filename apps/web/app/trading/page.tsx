import { ManualStopButton } from "../components/ManualStopButton";
import { RunSampleButton } from "../components/RunSampleButton";

type RiskStatus = {
  trading_mode: string;
  live_trading_enabled: boolean;
  manual_stop: boolean;
  max_order_quantity: number;
  max_single_position_ratio: number;
  max_total_position_ratio: number;
  daily_loss_limit: number;
};

type Position = {
  symbol: string;
  quantity: number;
  available_quantity: number;
  avg_cost: number;
};

type Order = {
  id: number;
  symbol: string;
  side: string;
  quantity: number;
  status: string;
};

type Fill = {
  id: number;
  symbol: string;
  side: string;
  quantity: number;
  price: number;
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

const apiBase = process.env.API_BASE_URL ?? "http://localhost:8000";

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

export default async function TradingPage() {
  const [risk, positions, orders, fills, report, runs] = await Promise.all([
    fetchJson<RiskStatus>("/risk/status", {
      trading_mode: "paper",
      live_trading_enabled: false,
      manual_stop: false,
      max_order_quantity: 0,
      max_single_position_ratio: 0,
      max_total_position_ratio: 0,
      daily_loss_limit: 0,
    }),
    fetchJson<Position[]>("/paper/positions", []),
    fetchJson<Order[]>("/paper/orders", []),
    fetchJson<Fill[]>("/paper/fills", []),
    fetchJson<PaperReport>("/paper/report", {
      summary: { run_count: 0, passed: 0, failed: 0, latest_evaluation: "none" },
    }),
    fetchJson<PaperRun[]>("/paper/runs", []),
  ]);

  return (
    <main className="tradingShell">
      <section className="tradingHero">
        <div>
          <p className="eyebrow">Paper Trading Console</p>
          <h1>虚拟盘交易面板</h1>
          <p>当前只运行本地模拟盘，真实交易和 QMT 下单保持关闭。</p>
        </div>
        <RunSampleButton />
      </section>

      <section className="tradingGrid">
        <article className="metricCard"><span>模式</span><strong>{risk.trading_mode}</strong></article>
        <article className="metricCard"><span>手动停止</span><strong>{risk.manual_stop ? "ON" : "OFF"}</strong></article>
        <article className="metricCard"><span>最近评估</span><strong>{report.summary.latest_evaluation}</strong></article>
        <article className="metricCard"><span>运行次数</span><strong>{report.summary.run_count}</strong></article>
      </section>

      <section className="tradePanel dangerPanel">
        <h2>风控</h2>
        <div className="riskItems">
          <span>真实交易：{risk.live_trading_enabled ? "启用" : "关闭"}</span>
          <span>最大单笔：{risk.max_order_quantity}</span>
          <span>单票上限：{(risk.max_single_position_ratio * 100).toFixed(0)}%</span>
          <span>总仓上限：{(risk.max_total_position_ratio * 100).toFixed(0)}%</span>
          <span>日亏损线：{(risk.daily_loss_limit * 100).toFixed(0)}%</span>
        </div>
        <ManualStopButton enabled={risk.manual_stop} />
      </section>

      <section className="tradePanel">
        <h2>运行记录</h2>
        <table>
          <thead><tr><th>ID</th><th>策略</th><th>标的</th><th>收益率</th><th>成功/拒单</th><th>评估</th></tr></thead>
          <tbody>
            {runs.map((row) => (
              <tr key={row.id}>
                <td>{row.id}</td><td>{row.strategy}</td><td>{row.symbol}</td>
                <td>{(row.return_rate * 100).toFixed(2)}%</td>
                <td>{row.filled_order_count}/{row.rejected_order_count}</td><td>{row.evaluation_status}</td>
              </tr>
            ))}
            {runs.length === 0 && <tr><td colSpan={6}>暂无运行记录</td></tr>}
          </tbody>
        </table>
      </section>

      <section className="tradingSplit">
        <section className="tradePanel">
          <h2>持仓</h2>
          <table>
            <thead><tr><th>代码</th><th>持仓</th><th>可用</th><th>成本</th></tr></thead>
            <tbody>
              {positions.map((row) => (
                <tr key={row.symbol}><td>{row.symbol}</td><td>{row.quantity}</td><td>{row.available_quantity}</td><td>{money(row.avg_cost)}</td></tr>
              ))}
              {positions.length === 0 && <tr><td colSpan={4}>暂无持仓</td></tr>}
            </tbody>
          </table>
        </section>

        <section className="tradePanel">
          <h2>订单</h2>
          <table>
            <thead><tr><th>ID</th><th>代码</th><th>方向</th><th>数量</th><th>状态</th></tr></thead>
            <tbody>
              {orders.map((row) => (
                <tr key={row.id}><td>{row.id}</td><td>{row.symbol}</td><td>{row.side}</td><td>{row.quantity}</td><td>{row.status}</td></tr>
              ))}
              {orders.length === 0 && <tr><td colSpan={5}>暂无订单</td></tr>}
            </tbody>
          </table>
        </section>
      </section>

      <section className="tradePanel">
        <h2>成交</h2>
        <table>
          <thead><tr><th>ID</th><th>代码</th><th>方向</th><th>数量</th><th>价格</th></tr></thead>
          <tbody>
            {fills.map((row) => (
              <tr key={row.id}><td>{row.id}</td><td>{row.symbol}</td><td>{row.side}</td><td>{row.quantity}</td><td>{money(row.price)}</td></tr>
            ))}
            {fills.length === 0 && <tr><td colSpan={5}>暂无成交</td></tr>}
          </tbody>
        </table>
      </section>
    </main>
  );
}
