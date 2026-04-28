const steps = [
  { title: "账号查询", status: "planned", detail: "读取资金、账号状态、连接状态；不产生订单。" },
  { title: "持仓同步", status: "planned", detail: "同步证券代码、持仓、可用、成本、最新市值。" },
  { title: "委托同步", status: "planned", detail: "同步当日委托、撤单、拒单原因和订单状态。" },
  { title: "模拟下单", status: "blocked", detail: "必须先通过风控；当前 QMT Broker 仍禁止执行。" },
  { title: "成交同步", status: "planned", detail: "同步成交回报，写入审计日志和持仓流水。" },
];

export default function QmtRoadmapPage() {
  return (
    <main className="terminalShell">
      <section className="terminalTopbar">
        <div>
          <p className="terminalEyebrow">QMT SIMULATION ROADMAP</p>
          <h1>QMT 模拟接入路线图</h1>
        </div>
        <div className="modeStack">
          <a className="statusPill muted" href="/qmt-preflight">接入检查</a>
          <a className="statusPill muted" href="/trading">返回交易面板</a>
        </div>
      </section>

      <section className="terminalPanel qmtRoadmapPanel">
        <div className="panelTitle"><h2>接入顺序</h2><span>NO LIVE ORDER</span></div>
        <div className="roadmapSteps">
          {steps.map((step, index) => (
            <article key={step.title} className={step.status === "blocked" ? "roadmapStep blocked" : "roadmapStep"}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <strong>{step.title}</strong>
              <em>{statusLabel(step.status)}</em>
              <p>{step.detail}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="terminalPanel qmtRoadmapPanel">
        <div className="panelTitle"><h2>完成标准</h2><span>ACCEPTANCE</span></div>
        <div className="forbiddenList">
          <span>所有同步动作必须写审计日志</span>
          <span>策略仍只输出信号，不能直接调用 Broker</span>
          <span>模拟下单必须经过风控模块</span>
          <span>LIVE_TRADING_ENABLED 必须保持 false</span>
        </div>
      </section>
    </main>
  );
}

function statusLabel(value: string): string {
  return value === "blocked" ? "BLOCKED" : "PLANNED";
}
