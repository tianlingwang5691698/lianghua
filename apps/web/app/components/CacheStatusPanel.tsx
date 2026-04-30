"use client";

import { useRouter } from "next/navigation";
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

type CacheWarmActionProps = {
  activeSymbol: string;
  className?: string;
  label?: string;
  provider: string;
};

type WarmResult = {
  status: "ok" | "failed";
  provider: string;
  rows?: number;
  start?: string | null;
  end?: string | null;
  path?: string;
  refreshed?: boolean;
  errorType?: string;
  message?: string;
};

type QuoteResult = {
  symbol: string;
  latest: number | null;
  change_pct: number | null;
  volume: number | null;
  source: string;
  live_attempted?: boolean;
  live_ok?: boolean;
  message?: string;
};

export function CacheStatusPanel({ activeSymbol, provider, status }: CacheStatusPanelProps) {
  const active = status.symbols.find((row) => row.symbol === activeSymbol);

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
      <CacheWarmAction activeSymbol={activeSymbol} provider={provider} />
    </div>
  );
}

export function CacheWarmAction({ activeSymbol, className = "", label = "刷新当前标的全历史缓存", provider }: CacheWarmActionProps) {
  const router = useRouter();
  const externalProvider = provider !== "csv";
  const [confirming, setConfirming] = useState(false);
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<WarmResult | null>(null);

  async function warmCache() {
    if (externalProvider && !confirming) {
      setResult(null);
      setConfirming(true);
      return;
    }
    setPending(true);
    setResult(null);
    try {
      const response = await fetch("/api/data/cache/warm", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ symbol: activeSymbol, provider, allow_network: provider !== "csv", limit: 20000 }),
      });
      const data = await response.json();
      if (!response.ok) {
        const detail = typeof data?.detail === "object" ? data.detail : { message: data?.detail ?? "warm failed" };
        setResult({
          status: "failed",
          provider: detail.provider ?? provider,
          errorType: detail.error_type ?? "Error",
          message: detail.message ?? "刷新失败：检查行情源或网络",
        });
        return;
      }
      if ((data.result?.rows ?? 0) <= 0) {
        setResult({
          status: "failed",
          provider: data.provider ?? provider,
          errorType: "NoData",
          message: "行情源返回 0 根K线，未刷新缓存",
        });
        return;
      }
      setResult({
        status: "ok",
        provider: data.provider,
        rows: data.result.rows,
        start: data.result.start,
        end: data.result.end,
        path: data.result.path,
        refreshed: true,
      });
      router.refresh();
      setConfirming(false);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className={`cacheWarmAction ${className}`}>
      <span className={provider === "csv" ? "cacheSourceHint local" : "cacheSourceHint network"}>
        {provider === "csv" ? "本地CSV刷新，不访问外部行情源" : `${provider.toUpperCase()} 外部行情刷新，可能受网络/限频影响`}
      </span>
      <button type="button" className="primaryButton" disabled={pending} onClick={warmCache}>
        {pending ? "刷新中..." : externalProvider && confirming ? "确认访问外部行情源" : label}
      </button>
      {confirming && externalProvider ? (
        <button type="button" className="secondaryButton" disabled={pending} onClick={() => setConfirming(false)}>
          取消
        </button>
      ) : null}
      {result && (
        <div className={`cacheResult ${result.status}`}>
          <strong>{result.status === "ok" ? "刷新成功" : "刷新失败"}</strong>
          {result.status === "ok" ? (
            <>
              <span>{result.provider} / {result.rows ?? 0} 根</span>
              <span>{result.start ?? "--"} → {result.end ?? "--"}</span>
              {result.refreshed ? <span>页面已重载</span> : null}
              <small>{result.path}</small>
            </>
          ) : (
            <>
              <span>{result.provider} / {result.errorType}</span>
              <small>{result.message}</small>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export function LiveQuoteAction({ activeSymbol, provider }: { activeSymbol: string; provider: string }) {
  const externalProvider = provider === "hybrid" || provider === "eastmoney";
  const [pending, setPending] = useState(false);
  const [quote, setQuote] = useState<QuoteResult | null>(null);

  async function refreshQuote() {
    if (!externalProvider || pending) return;
    setPending(true);
    setQuote(null);
    try {
      const response = await fetch(`/api/data/quote?symbol=${encodeURIComponent(activeSymbol)}&live=true`, { cache: "no-store" });
      const data = await response.json();
      setQuote({
        symbol: data.symbol ?? activeSymbol,
        latest: typeof data.latest === "number" ? data.latest : null,
        change_pct: typeof data.change_pct === "number" ? data.change_pct : null,
        volume: typeof data.volume === "number" ? data.volume : null,
        source: data.source ?? "none",
        live_attempted: data.live_attempted,
        live_ok: data.live_ok,
        message: data.message,
      });
    } catch (error) {
      setQuote({
        symbol: activeSymbol,
        latest: null,
        change_pct: null,
        volume: null,
        source: "none",
        live_attempted: true,
        live_ok: false,
        message: error instanceof Error ? error.message : "实时行情请求失败",
      });
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="liveQuoteAction">
      <button type="button" className="secondaryButton" disabled={!externalProvider || pending} onClick={refreshQuote}>
        {pending ? "实时请求中..." : "取实时价"}
      </button>
      {quote ? (
        <span className={quote.live_ok ? "upText" : "mutedText"}>
          {quote.live_ok && quote.latest !== null
            ? `${quote.source} ${quote.latest.toFixed(2)} ${quote.change_pct !== null ? `${(quote.change_pct * 100).toFixed(2)}%` : ""}`
            : `实时失败，显示${quote.source === "none" ? "无数据" : quote.source}`}
        </span>
      ) : (
        <span className="mutedText">默认不联网</span>
      )}
    </div>
  );
}
