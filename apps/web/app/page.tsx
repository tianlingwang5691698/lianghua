const cards = [
  ["交易模式", "Paper"],
  ["实盘开关", "Disabled"],
  ["当前阶段", "Repo Foundation"],
];

export default function Home() {
  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">A-Share Quant Trading</p>
        <h1>量化交易控制台</h1>
        <p>先回测和模拟盘，实盘接入默认关闭。</p>
      </section>
      <section className="grid">
        {cards.map(([label, value]) => (
          <article className="card" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </article>
        ))}
      </section>
    </main>
  );
}
