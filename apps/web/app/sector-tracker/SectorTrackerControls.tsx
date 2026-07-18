"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

type SectorTrackerControlsProps = {
  longMa: number;
  period: string;
  query: string;
  shortMa: number;
};

export function SectorTrackerControls({ longMa, period, query, shortMa }: SectorTrackerControlsProps) {
  const router = useRouter();
  const [refreshing, setRefreshing] = useState(false);
  const [message, setMessage] = useState("");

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
          bar_limit: Math.max(longMa + 500, 600),
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "刷新失败");
      setMessage(`已同步 ${payload.catalog ?? 0} 个国联自选板块`);
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "刷新失败");
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <div className="sectorTrackerControls">
      <form className="sectorTrackerFilter" method="get">
        <input name="kind" type="hidden" value="watchlist" />
        <label>
          周期
          <select name="period" defaultValue={period}>
            <option value="5m">5分钟</option>
            <option value="15m">15分钟</option>
            <option value="30m">30分钟</option>
            <option value="60m">60分钟</option>
            <option value="day">日线</option>
          </select>
        </label>
        <label>
          短均线
          <input name="short_ma" type="number" min="2" max="500" defaultValue={shortMa} />
        </label>
        <label>
          长均线
          <input name="long_ma" type="number" min="2" max="500" defaultValue={longMa} />
        </label>
        <label className="sectorSearchField">
          搜索板块
          <input name="q" type="search" defaultValue={query} placeholder="自选板块名称" />
        </label>
        <button type="submit">应用设置</button>
      </form>
      <div className="sectorRefreshAction">
        <button type="button" onClick={refreshMarketData} disabled={refreshing}>
          {refreshing ? "同步中" : "同步自选板块"}
        </button>
        <span>{message || `国联自选·成分股等权${periodLabel(period)}K线`}</span>
      </div>
    </div>
  );
}

function periodLabel(period: string): string {
  return period === "day" ? "日线" : period.replace("m", "分钟");
}
