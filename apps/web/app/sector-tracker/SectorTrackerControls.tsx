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
  ["week", "周线"],
] as const;

export function SectorTrackerControls({ code, longMa, name, period, query, shortMa, symbol }: SectorTrackerControlsProps) {
  const router = useRouter();
  const [refreshScope, setRefreshScope] = useState<"current" | "all" | null>(null);
  const [message, setMessage] = useState("");
  const barLimit = syncBarLimit(period, longMa);
  const refreshing = refreshScope !== null;

  async function refreshMarketData(allPeriods: boolean) {
    setRefreshScope(allPeriods ? "all" : "current");
    setMessage("");
    try {
      const response = await fetch("/api/sector-tracker/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          allow_network: true,
          kind: "all",
          max_sectors: 100,
          period,
          bar_limit: barLimit,
          all_periods: allPeriods,
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "刷新失败");
      await pollRefreshJob(payload.job_id);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "刷新失败");
    } finally {
      setRefreshScope(null);
    }
  }

  async function pollRefreshJob(jobId: string) {
    let lastDone = -1;
    for (;;) {
      const response = await fetch(`/api/sector-tracker/refresh/${encodeURIComponent(jobId)}`, { cache: "no-store" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "进度读取失败");
      const done = Number(payload.done ?? 0);
      const total = Number(payload.total ?? 0);
      setMessage(`${done}/${total || "?"} · ${payload.current ?? "同步中"}${payload.failed ? ` · 失败${payload.failed}` : ""}`);
      if (done !== lastDone) {
        lastDone = done;
        router.refresh();
      }
      if (payload.status === "completed") return;
      if (payload.status === "failed") throw new Error(payload.error ?? "同步失败");
      await new Promise((resolve) => window.setTimeout(resolve, 1000));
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
        <button type="button" onClick={() => void refreshMarketData(false)} disabled={refreshing}>
          {refreshScope === "current" ? "当前周期同步中" : "同步当前周期"}
        </button>
        <details>
          <summary>更多同步</summary>
          <form onSubmit={(event) => {
            event.preventDefault();
            void refreshMarketData(true);
          }}>
            <button type="submit" disabled={refreshing} title="耗时较长，仅在需要重建全部周期数据时使用">
              {refreshScope === "all" ? "全部周期同步中" : "同步全部周期"}
            </button>
          </form>
        </details>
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
