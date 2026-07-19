"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { syncBarLimit } from "./syncBudget";

type SectorTrackerControlsProps = {
  code: string;
  longMa: number;
  name: string;
  period: string;
  query: string;
  shortMa: number;
  symbol: string;
};

const periods = [
  ["5m", "5分"],
  ["15m", "15分"],
  ["30m", "30分"],
  ["60m", "60分"],
  ["day", "日线"],
] as const;

export function SectorTrackerControls({ code, longMa, name, period, query, shortMa, symbol }: SectorTrackerControlsProps) {
  const router = useRouter();
  const [refreshing, setRefreshing] = useState(false);
  const [message, setMessage] = useState("");
  const barLimit = syncBarLimit(period, longMa);

  async function refreshMarketData() {
    setRefreshing(true);
    setMessage("");
    try {
      const response = await fetch("/api/sector-tracker/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          allow_network: true,
          kind: "watchlist",
          max_sectors: 40,
          period,
          bar_limit: barLimit,
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "刷新失败");
      setMessage(`已同步 ${payload.catalog ?? 0} 个板块 · 每个最多${barLimit}根`);
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "刷新失败");
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <section className="sectorTrackerControls">
      <nav className="sectorPeriodTabs" aria-label="K线周期">
        {periods.map(([value, label]) => (
          <a key={value} className={period === value ? "active" : ""} href={periodHref(value, code, symbol, name, query, shortMa, longMa)}>{label}</a>
        ))}
      </nav>
      <form className="sectorTrackerFilter" method="get">
        <input name="kind" type="hidden" value="watchlist" />
        <input name="code" type="hidden" value={code} />
        <input name="period" type="hidden" value={period} />
        {symbol ? <input name="symbol" type="hidden" value={symbol} /> : null}
        {name ? <input name="name" type="hidden" value={name} /> : null}
        <input name="short_ma" type="hidden" value={shortMa} />
        <input name="long_ma" type="hidden" value={longMa} />
        <label className="sectorSearchField">
          <input name="q" type="search" defaultValue={query} placeholder="搜索关注板块" />
        </label>
        <button type="submit">搜索</button>
      </form>
      <div className="sectorRefreshAction">
        <button type="button" onClick={refreshMarketData} disabled={refreshing}>{refreshing ? "同步中" : "同步行情"}</button>
        <details>
          <summary>均线设置</summary>
          <form method="get">
            <input name="code" type="hidden" value={code} />
            <input name="period" type="hidden" value={period} />
            {symbol ? <input name="symbol" type="hidden" value={symbol} /> : null}
            {name ? <input name="name" type="hidden" value={name} /> : null}
            {query ? <input name="q" type="hidden" value={query} /> : null}
            <label>MA <input name="short_ma" type="number" min="2" max="500" defaultValue={shortMa} /></label>
            <label>MA <input name="long_ma" type="number" min="2" max="500" defaultValue={longMa} /></label>
            <button type="submit">应用</button>
          </form>
        </details>
        <span>{message || `同步上限${barLimit}根`}</span>
      </div>
    </section>
  );
}

function periodHref(period: string, code: string, symbol: string, name: string, query: string, shortMa: number, longMa: number): string {
  const params = new URLSearchParams({ code, period, short_ma: String(shortMa), long_ma: String(longMa) });
  if (symbol) params.set("symbol", symbol);
  if (name) params.set("name", name);
  if (query) params.set("q", query);
  return `/sector-tracker?${params.toString()}`;
}
