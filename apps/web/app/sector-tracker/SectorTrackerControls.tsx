"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

type SectorTrackerControlsProps = {
  kind: string;
  longMa: number;
  query: string;
  shortMa: number;
};

export function SectorTrackerControls({ kind, longMa, query, shortMa }: SectorTrackerControlsProps) {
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
          kind,
          max_sectors: 16,
          period: "15m",
          bar_limit: Math.max(longMa + 500, 600),
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "刷新失败");
      setMessage(`已刷新 ${payload.completed?.length ?? 0} 个板块`);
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
        <label>
          范围
          <select name="kind" defaultValue={kind}>
            <option value="all">全部板块</option>
            <option value="industry">行业板块</option>
            <option value="concept">概念板块</option>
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
          <input name="q" type="search" defaultValue={query} placeholder="名称或BK代码" />
        </label>
        <button type="submit">应用设置</button>
      </form>
      <div className="sectorRefreshAction">
        <button type="button" onClick={refreshMarketData} disabled={refreshing}>
          {refreshing ? "刷新中" : "刷新行情"}
        </button>
        <span>{message || "原生15分钟板块K线"}</span>
      </div>
    </div>
  );
}
