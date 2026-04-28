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

type ChecklistItem = {
  key: string;
  label: string;
  ready: boolean;
  detail: string;
};

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

async function fetchJson<T>(path: string, fallback: T): Promise<T> {
  try {
    const response = await fetch(`${apiBase}${path}`, { cache: "no-store" });
    if (!response.ok) return fallback;
    return (await response.json()) as T;
  } catch {
    return fallback;
  }
}

export default async function QmtPreflightPage() {
  const [status, checklist] = await Promise.all([
    fetchJson<QmtStatus>("/qmt/status", {
      enabled: false,
      configured: false,
      account_id_set: false,
      client_path_set: false,
      live_trading_enabled: false,
      market_data: { enabled: false, configured: false, connected: false, status: "disabled" },
      environment: {},
    }),
    fetchJson<ChecklistItem[]>("/qmt/checklist", []),
  ]);

  return (
    <main className="terminalShell">
      <section className="terminalTopbar">
        <div>
          <p className="terminalEyebrow">QMT PREFLIGHT</p>
          <h1>QMT 接入准备页</h1>
        </div>
        <div className="modeStack">
          <a className="statusPill muted" href="/qmt-roadmap">模拟路线</a>
          <a className="statusPill muted" href="/qmt-setup">配置向导</a>
          <a className="statusPill muted" href="/trading">返回交易面板</a>
        </div>
      </section>

      <section className="qmtPreflightGrid">
        <article className="terminalPanel qmtSummary">
          <div className="panelTitle"><h2>当前状态</h2><span>{status.market_data.status}</span></div>
          <div className="riskItems">
            <span>QMT {status.enabled ? "ON" : "OFF"}</span>
            <span>账号 {status.account_id_set ? "已配置" : "缺失"}</span>
            <span>客户端 {status.client_path_set ? "已配置" : "缺失"}</span>
            <span>实盘 {status.live_trading_enabled ? "ON" : "OFF"}</span>
          </div>
          <p className="qmtEnvNote">当前页面只检查接入条件，不提供 QMT 下单。</p>
        </article>

        <article className="terminalPanel qmtChecklistPanel">
          <div className="panelTitle"><h2>接入清单</h2><span>{checklist.filter((item) => item.ready).length}/{checklist.length}</span></div>
          <div className="qmtChecklist largeChecklist">
            {checklist.map((item) => (
              <div key={item.key} className={item.ready ? "ready" : "blocked"}>
                <strong>{item.label}</strong>
                <span>{item.ready ? "READY" : "WAIT"}</span>
                <small>{item.detail}</small>
              </div>
            ))}
          </div>
        </article>

        <article className="terminalPanel qmtEnvPanel">
          <div className="panelTitle"><h2>环境变量</h2><span>READ ONLY</span></div>
          <table>
            <tbody>
              {Object.entries(status.environment).map(([key, value]) => (
                <tr key={key}><th>{key}</th><td>{value}</td></tr>
              ))}
            </tbody>
          </table>
        </article>
      </section>
    </main>
  );
}
