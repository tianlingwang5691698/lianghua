"use client";

import { useState } from "react";

type CacheSymbol = {
  symbol: string;
  cached: boolean;
  rows?: number;
  first_date?: string | null;
  latest_date?: string | null;
  latest_close?: number | null;
};

type CacheStatus = {
  path: string;
  total: number;
  ready: number;
  missing: number;
  symbols: CacheSymbol[];
};

type CacheStatusPanelProps = {
  activeSymbol: string;
  provider: string;
  status: CacheStatus;
};

export function CacheStatusPanel({ activeSymbol, provider, status }: CacheStatusPanelProps) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const active = status.symbols.find((row) => row.symbol === activeSymbol);

  async function warmCache() {
    setPending(true);
    setMessage("");
    try {
      const response = await fetch("/api/data/cache/warm", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ symbol: activeSymbol, provider, allow_network: provider !== "csv", limit: 20000 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.detail ?? "warm failed");
      setMessage(`已缓存 ${data.result.rows} 根：${data.result.start ?? "--"} 至 ${data.result.end ?? "--"}`);
      window.location.reload();
    } catch {
      setMessage("刷新失败：检查行情源或网络");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="cachePanel">
      <div className="panelTitle subTitle"><h3>缓存状态</h3><span>{status.ready}/{status.total}</span></div>
      <div className="cacheStats">
        <span>当前 {active?.cached ? "已缓存" : "未缓存"}</span>
        <span>行数 {active?.rows ?? 0}</span>
        <span>{active?.first_date ?? "--"} → {active?.latest_date ?? "--"}</span>
      </div>
      <div className="cacheMeta">
        <span>行情源 {provider}</span>
        <span>缺失 {status.missing}</span>
        <span>最新 {active?.latest_close?.toFixed(2) ?? "--"}</span>
      </div>
      <button type="button" className="primaryButton" disabled={pending} onClick={warmCache}>
        {pending ? "刷新中..." : "刷新当前标的全历史缓存"}
      </button>
      {message && <small>{message}</small>}
    </div>
  );
}
