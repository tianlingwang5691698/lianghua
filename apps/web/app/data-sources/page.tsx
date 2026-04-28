type Capability = {
  id: string;
  name: string;
  status: string;
  available: string[];
  not_connected: string[];
  use_for: string;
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

export default async function DataSourcesPage() {
  const rows = await fetchJson<Capability[]>("/data/capabilities", []);

  return (
    <main className="terminalShell">
      <section className="terminalTopbar">
        <div>
          <p className="terminalEyebrow">REAL MARKET CAPABILITY</p>
          <h1>行情源能力页</h1>
        </div>
        <div className="modeStack">
          <a className="statusPill muted" href="/qmt-preflight">QMT准备</a>
          <a className="statusPill muted" href="/trading">返回交易面板</a>
        </div>
      </section>
      <section className="capabilityGrid">
        {rows.map((row) => (
          <article key={row.id} className="terminalPanel capabilityCard">
            <div className="panelTitle"><h2>{row.name}</h2><span>{statusLabel(row.status)}</span></div>
            <p>{row.use_for}</p>
            <div className="capabilityColumns">
              <div><h3>已可用 / 可接入</h3>{row.available.map((item) => <span key={item} className="safeItem">{item}</span>)}</div>
              <div><h3>未接入 / 不可用</h3>{row.not_connected.map((item) => <span key={item} className="blockedItem">{item}</span>)}</div>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}

function statusLabel(value: string): string {
  return {
    active: "ACTIVE",
    ready: "READY",
    enabled_not_configured: "NEED CONFIG",
    disabled: "DISABLED",
  }[value] ?? value;
}
