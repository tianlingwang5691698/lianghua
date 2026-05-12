"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

type CacheStatusRow = { symbol: string; name?: string };
type CacheStatus = { symbols?: CacheStatusRow[] };
type DataStatus = { provider?: string };

const PERIODS = ["day", "30m"] as const;

export function DailyPlanRefreshButton() {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [message, setMessage] = useState("");
  const [progress, setProgress] = useState({ done: 0, total: 0, failed: 0, current: "" });

  async function run() {
    if (!confirming) {
      setMessage("将联网刷新监控股票 day + 30m 缓存，然后重新生成 Top 12。");
      setConfirming(true);
      return;
    }
    setPending(true);
    setMessage("");
    setProgress({ done: 0, total: 0, failed: 0, current: "" });
    try {
      const provider = await loadProvider();
      const symbols = await loadSymbols();
      const jobs = symbols.flatMap((symbol) => PERIODS.map((period) => ({ symbol, period })));
      let failed = 0;
      for (let index = 0; index < jobs.length; index += 1) {
        const job = jobs[index];
        setProgress({ done: index, total: jobs.length, failed, current: `${job.symbol} ${job.period}` });
        const ok = await warm(job.symbol, job.period, provider);
        if (!ok) failed += 1;
        setProgress({ done: index + 1, total: jobs.length, failed, current: `${job.symbol} ${job.period}` });
      }
      setMessage(`刷新完成 ${jobs.length - failed}/${jobs.length}${failed ? `，失败 ${failed}` : ""}；Top 12 已重新读取最新缓存。`);
      setConfirming(false);
      router.refresh();
    } catch {
      setMessage("刷新失败：检查 API 服务或行情源配置。");
    } finally {
      setPending(false);
    }
  }

  return (
    <span className="planAutoReview dailyRefreshAction">
      <button type="button" disabled={pending} onClick={run}>
        {pending ? "刷新中" : confirming ? "确认刷新行情并重排" : "刷新行情 / 重排Top12"}
      </button>
      {confirming && !pending ? <button type="button" onClick={() => setConfirming(false)}>取消</button> : null}
      {pending ? <em>{progress.done}/{progress.total} {progress.current} 失败 {progress.failed}</em> : null}
      {message ? <em>{message}</em> : null}
    </span>
  );
}

async function loadProvider(): Promise<string> {
  const response = await fetch("/api/data/status", { cache: "no-store" });
  if (!response.ok) return "hybrid";
  const data = (await response.json()) as DataStatus;
  return data.provider || "hybrid";
}

async function loadSymbols(): Promise<string[]> {
  const response = await fetch("/api/data/cache/status", { cache: "no-store" });
  if (!response.ok) throw new Error("cache status failed");
  const data = (await response.json()) as CacheStatus;
  const symbols = (data.symbols || []).map((row) => row.symbol).filter(Boolean);
  return [...new Set(symbols)];
}

async function warm(symbol: string, period: string, provider: string): Promise<boolean> {
  try {
    const response = await fetch("/api/data/cache/warm", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ symbol, provider, allow_network: provider !== "csv", limit: 20000, period }),
    });
    const data = await response.json().catch(() => ({}));
    return response.ok && (data.result?.rows ?? 0) > 0;
  } catch {
    return false;
  }
}
