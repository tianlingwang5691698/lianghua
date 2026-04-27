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
  const [account, positions, orders, fills] = await Promise.all([
    fetchJson<Account>("/paper/account", { cash: 0, market_value: 0, total_assets: 0 }),
    fetchJson<Position[]>("/paper/positions", []),
    fetchJson<Order[]>("/paper/orders", []),
    fetchJson<Fill[]>("/paper/fills", []),
  ]);

  const cards = [
    ["交易模式", "Paper"],
    ["现金", money(account.cash)],
    ["总资产", money(account.total_assets)],
  ];

  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">A-Share Quant Trading</p>
        <h1>量化交易控制台</h1>
        <p>模拟盘验证中，实盘接入默认关闭。</p>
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
