const envRows = [
  ["TRADING_MODE", "paper"],
  ["LIVE_TRADING_ENABLED", "false"],
  ["QMT_ENABLED", "false"],
  ["QMT_ACCOUNT_ID", "your_qmt_account_id"],
  ["QMT_CLIENT_PATH", "C:\\path\\to\\qmt"],
  ["MARKET_DATA_PROVIDER", "csv"],
];

const futureRows = [
  ["TRADING_MODE", "paper"],
  ["LIVE_TRADING_ENABLED", "false"],
  ["QMT_ENABLED", "true"],
  ["MARKET_DATA_PROVIDER", "qmt"],
];

export default function QmtSetupPage() {
  return (
    <main className="terminalShell">
      <section className="terminalTopbar">
        <div>
          <p className="terminalEyebrow">QMT WINDOWS SETUP</p>
          <h1>QMT 配置向导</h1>
        </div>
        <div className="modeStack">
          <a className="statusPill muted" href="/qmt-roadmap">模拟路线</a>
          <a className="statusPill muted" href="/qmt-preflight">接入检查</a>
          <a className="statusPill muted" href="/trading">返回交易面板</a>
        </div>
      </section>

      <section className="setupGuideGrid">
        <article className="terminalPanel setupCard">
          <div className="panelTitle"><h2>Windows 必备</h2><span>REQUIRED</span></div>
          <ul>
            <li>Windows 机器</li>
            <li>券商开通 QMT 或 miniQMT 权限</li>
            <li>已安装 QMT / miniQMT 客户端</li>
            <li>Python 环境可导入 xtquant</li>
            <li>先保持 QMT_ENABLED=false</li>
          </ul>
        </article>

        <article className="terminalPanel setupCard">
          <div className="panelTitle"><h2>安全 .env</h2><span>NOW</span></div>
          <ConfigTable rows={envRows} />
        </article>

        <article className="terminalPanel setupCard">
          <div className="panelTitle"><h2>未来模拟盘</h2><span>AFTER REVIEW</span></div>
          <ConfigTable rows={futureRows} />
          <p>只有完成 QMT 适配器实现和审查后，才允许切换到 qmt 行情源。</p>
        </article>

        <article className="terminalPanel setupCard wideSetupCard">
          <div className="panelTitle"><h2>禁止项</h2><span>GUARDRAILS</span></div>
          <div className="forbiddenList">
            <span>不要设置 LIVE_TRADING_ENABLED=true</span>
            <span>不要在 .env 写入账号密码或交易密码</span>
            <span>不要在 QmtBroker 未实现前启用 QMT 下单</span>
            <span>不要绕过风控模块</span>
          </div>
        </article>
      </section>
    </main>
  );
}

function ConfigTable({ rows }: { rows: string[][] }) {
  return (
    <table>
      <tbody>
        {rows.map(([key, value]) => <tr key={key}><th>{key}</th><td>{value}</td></tr>)}
      </tbody>
    </table>
  );
}
