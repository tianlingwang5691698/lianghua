import { ManualStopButton } from "./components/ManualStopButton";
import { RunSampleButton } from "./components/RunSampleButton";

type Account = {
  cash: number;
  market_value: number;
  total_assets: number;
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
  price: number | null;
  status: string;
};

type Fill = {
  id: number;
  order_id: number | null;
  symbol: string;
  side: string;
  quantity: number;
  price: number;
};

type RiskStatus = {
  trading_mode: string;
  live_trading_enabled: boolean;
  manual_stop: boolean;
  max_order_quantity: number;
  max_single_position_ratio: number;
  max_total_position_ratio: number;
  daily_loss_limit: number;
};

type QmtStatus = {
  enabled: boolean;
  configured: boolean;
  account_id_set: boolean;
  client_path_set: boolean;
  live_trading_enabled: boolean;
};

type DataStatus = {
  provider: string;
  path: string;
  live: boolean;
  tushare_enabled: boolean;
  tushare_token_set: boolean;
};

type HealthStatus = {
  status: string;
};

type ConfigStatus = {
  app_env: string;
  trading_mode: string;
  database_url_set: boolean;
  live_trading_enabled: boolean;
  qmt_enabled: boolean;
  manual_stop: boolean;
  paper_min_return_rate: number;
  paper_max_rejected_orders: number;
  ok: boolean;
  errors: string[];
};

type AuditLog = {
  id: number;
  actor: string;
  action: string;
  target_type: string;
  target_id: string | null;
  detail: string | null;
  created_at: string | null;
};

type PaperRun = {
  id: number;
  strategy: string;
  symbol: string;
  initial_cash: number;
  final_cash: number;
  return_rate: number;
  order_count: number;
  filled_order_count: number;
  rejected_order_count: number;
  position_count: number;
  evaluation_status: string;
  evaluation_reason: string | null;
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

export default async function Home() {
  const [
    account,
    positions,
    orders,
    fills,
    risk,
    qmt,
    dataStatus,
    apiHealth,
    dbHealth,
    configStatus,
    auditLogs,
    paperRuns,
    paperReport,
  ] = await Promise.all([
    fetchJson<Account>("/paper/account", { cash: 0, market_value: 0, total_assets: 0 }),
    fetchJson<Position[]>("/paper/positions", []),
    fetchJson<Order[]>("/paper/orders", []),
    fetchJson<Fill[]>("/paper/fills", []),
    fetchJson<RiskStatus>("/risk/status", {
      trading_mode: "paper",
      live_trading_enabled: false,
      manual_stop: false,
      max_order_quantity: 0,
      max_single_position_ratio: 0,
      max_total_position_ratio: 0,
      daily_loss_limit: 0,
    }),
    fetchJson<QmtStatus>("/qmt/status", {
      enabled: false,
      configured: false,
      account_id_set: false,
      client_path_set: false,
      live_trading_enabled: false,
    }),
    fetchJson<DataStatus>("/data/status", {
      provider: "csv",
      path: "data/sample",
      live: false,
      tushare_enabled: false,
      tushare_token_set: false,
    }),
    fetchJson<HealthStatus>("/health", { status: "down" }),
    fetchJson<HealthStatus>("/health/db", { status: "down" }),
    fetchJson<ConfigStatus>("/config/status", {
      app_env: "unknown",
      trading_mode: "paper",
      database_url_set: false,
      live_trading_enabled: false,
      qmt_enabled: false,
      manual_stop: false,
      paper_min_return_rate: 0,
      paper_max_rejected_orders: 0,
      ok: false,
      errors: ["config status unavailable"],
    }),
    fetchJson<AuditLog[]>("/audit/logs", []),
    fetchJson<PaperRun[]>("/paper/runs", []),
    fetchJson<PaperReport>("/paper/report", {
      summary: {
        run_count: 0,
        passed: 0,
        failed: 0,
        latest_evaluation: "none",
      },
    }),
  ]);

  const cards = [
    ["交易模式", risk.trading_mode],
    ["手动停止", risk.manual_stop ? "ON" : "OFF"],
    ["单笔上限", String(risk.max_order_quantity)],
  ];

  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">A-Share Quant Trading</p>
        <h1>量化交易控制台</h1>
        <p>模拟盘验证中，实盘接入默认关闭。</p>
        <p><a className="primaryButton" href="/daily-plan">今日复盘 / 明日计划</a></p>
        <RunSampleButton />
      </section>

      <section className="grid">
        {cards.map(([label, value]) => (
          <article className="card" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </article>
        ))}
      </section>

      <section className="panel healthPanel">
        <h2>系统健康</h2>
        <div className="riskItems">
          <span>API：{apiHealth.status}</span>
          <span>数据库：{dbHealth.status}</span>
          <span>配置：{configStatus.ok ? "安全" : "异常"}</span>
          <span>配置错误：{configStatus.errors.length}</span>
        </div>
      </section>

      <section className="panel configPanel">
        <h2>启动配置</h2>
        <div className="riskItems">
          <span>环境：{configStatus.app_env}</span>
          <span>模式：{configStatus.trading_mode}</span>
          <span>数据库：{configStatus.database_url_set ? "已设置" : "未设置"}</span>
          <span>实盘：{configStatus.live_trading_enabled ? "启用" : "关闭"}</span>
          <span>QMT：{configStatus.qmt_enabled ? "启用" : "禁用"}</span>
          <span>手动停止：{configStatus.manual_stop ? "ON" : "OFF"}</span>
          <span>纸盘最低收益：{(configStatus.paper_min_return_rate * 100).toFixed(2)}%</span>
          <span>纸盘最大拒单：{configStatus.paper_max_rejected_orders}</span>
        </div>
      </section>

      <section className="panel riskPanel">
        <h2>风控状态</h2>
        <div className="riskItems">
          <span>实盘开关：{risk.live_trading_enabled ? "启用" : "关闭"}</span>
          <span>手动停止：{risk.manual_stop ? "已停止" : "未停止"}</span>
          <span>最大单笔：{risk.max_order_quantity}</span>
          <span>单票上限：{(risk.max_single_position_ratio * 100).toFixed(0)}%</span>
          <span>总仓上限：{(risk.max_total_position_ratio * 100).toFixed(0)}%</span>
          <span>日亏损线：{(risk.daily_loss_limit * 100).toFixed(0)}%</span>
        </div>
        <ManualStopButton enabled={risk.manual_stop} />
      </section>

      <section className="panel dataPanel">
        <h2>数据源</h2>
        <div className="riskItems">
          <span>来源：{dataStatus.provider}</span>
          <span>路径：{dataStatus.path}</span>
          <span>实时：{dataStatus.live ? "是" : "否"}</span>
          <span>Tushare：{dataStatus.tushare_enabled ? "启用" : "禁用"}</span>
          <span>Token：{dataStatus.tushare_token_set ? "已设置" : "未设置"}</span>
        </div>
      </section>

      <section className="panel">
        <h2>纸盘报告</h2>
        <div className="riskItems">
          <span>运行次数：{paperReport.summary.run_count}</span>
          <span>通过：{paperReport.summary.passed}</span>
          <span>失败：{paperReport.summary.failed}</span>
          <span>最近评估：{paperReport.summary.latest_evaluation}</span>
        </div>
      </section>

      <section className="panel qmtPanel">
        <h2>QMT 状态</h2>
        <div className="riskItems">
          <span>适配器：{qmt.enabled ? "启用" : "禁用"}</span>
          <span>配置：{qmt.configured ? "已配置" : "未完整配置"}</span>
          <span>账户：{qmt.account_id_set ? "已设置" : "未设置"}</span>
          <span>客户端路径：{qmt.client_path_set ? "已设置" : "未设置"}</span>
        </div>
      </section>

      <section className="panel auditPanel">
        <h2>审计事件</h2>
        <table>
          <thead><tr><th>ID</th><th>动作</th><th>对象</th><th>说明</th></tr></thead>
          <tbody>
            {auditLogs.map((row) => (
              <tr key={row.id}>
                <td>{row.id}</td>
                <td>{row.action}</td>
                <td>{row.target_type}</td>
                <td>{row.detail ?? "-"}</td>
              </tr>
            ))}
            {auditLogs.length === 0 && <tr><td colSpan={4}>暂无审计事件</td></tr>}
          </tbody>
        </table>
      </section>

      <section className="panel">
        <h2>模拟盘运行记录</h2>
        <table>
          <thead><tr><th>ID</th><th>策略</th><th>标的</th><th>收益率</th><th>成功/拒单</th><th>评估</th></tr></thead>
          <tbody>
            {paperRuns.map((row) => (
              <tr key={row.id}>
                <td>{row.id}</td>
                <td>{row.strategy}</td>
                <td>{row.symbol}</td>
                <td>{(row.return_rate * 100).toFixed(2)}%</td>
                <td>{row.filled_order_count}/{row.rejected_order_count}</td>
                <td>{row.evaluation_status}</td>
              </tr>
            ))}
            {paperRuns.length === 0 && <tr><td colSpan={6}>暂无运行记录</td></tr>}
          </tbody>
        </table>
      </section>

      <section className="panel">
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

      <section className="split">
        <div className="panel">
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
        </div>

        <div className="panel">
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
        </div>
      </section>
    </main>
  );
}
