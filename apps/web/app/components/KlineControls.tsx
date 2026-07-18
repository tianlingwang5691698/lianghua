"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

type KlineControlsProps = {
  activeSymbol: string;
  activePeriod: string;
  maQuery: string;
  indicators: string[];
  activeStrategy: string;
};

const breakoutPeriods = ["5m", "15m", "30m", "60m", "day"];
const otherPeriods = ["1m", "week", "month", "year"];
const indicatorOptions = ["ma", "boll", "macd", "volume"];
const strategyOptions = [
  { value: "short_swing_1_2d", label: "短线" },
  { value: "ma_reversion_w_macd", label: "反弹" },
  { value: "main_wave_trend_v2", label: "主升V2" },
  { value: "main_wave_trend_v3", label: "主升V3" },
];
const klineLayoutStorageKey = "quant.kline.layout.v1";
const klineParamKeys = ["period", "ma", "indicators", "strategy"];

export function KlineControls({ activeSymbol, activePeriod, maQuery, indicators, activeStrategy }: KlineControlsProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const layoutReadyRef = useRef(false);
  const [maValue, setMaValue] = useState(maQuery);

  useEffect(() => {
    setMaValue(maQuery);
  }, [maQuery]);

  useEffect(() => {
    if (layoutReadyRef.current) return;
    layoutReadyRef.current = true;
    if (klineParamKeys.some((key) => searchParams.has(key))) return;
    try {
      const layout = JSON.parse(window.localStorage.getItem(klineLayoutStorageKey) ?? "{}");
      const params = new URLSearchParams(searchParams.toString());
      params.set("symbol", activeSymbol);
      if (typeof layout.period === "string") params.set("period", layout.period);
      if (typeof layout.ma === "string") params.set("ma", layout.ma);
      if (typeof layout.indicators === "string") params.set("indicators", layout.indicators);
      params.set("strategy", "main_wave_trend_v2");
      if (params.toString() !== searchParams.toString()) router.replace(`/trading?${params.toString()}`, { scroll: false });
    } catch {
      // Ignore corrupt local layout state.
    }
  }, [activeSymbol, router, searchParams]);

  useEffect(() => {
    if (!layoutReadyRef.current) return;
    window.localStorage.setItem(klineLayoutStorageKey, JSON.stringify({
      period: activePeriod,
      ma: maQuery,
      indicators: indicators.join(","),
      strategy: activeStrategy,
    }));
  }, [activePeriod, activeStrategy, indicators, maQuery]);

  function update(next: Record<string, string>) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    for (const [key, value] of Object.entries(next)) params.set(key, value);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function toggleIndicator(value: string) {
    const next = indicators.includes(value)
      ? indicators.filter((item) => item !== value)
      : [...indicators, value];
    update({ indicators: next.join(",") || "volume" });
  }

  function resetKlineLayout() {
    window.localStorage.removeItem(klineLayoutStorageKey);
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    for (const key of klineParamKeys) params.delete(key);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  return (
    <div className="klineControls">
      <div className="periodTabs">
        <b>突破级别</b>
        {breakoutPeriods.map((period) => (
          <button key={period} type="button" className={period === activePeriod ? "active" : ""} onClick={() => update({ period })}>
            {periodLabel(period)}
          </button>
        ))}
        <span className="otherPeriodTabs">
          {otherPeriods.map((period) => (
            <button key={period} type="button" className={period === activePeriod ? "active" : ""} onClick={() => update({ period })}>
              {periodLabel(period)}
            </button>
          ))}
        </span>
      </div>
      <div className="indicatorControls">
        <label>均线<input value={maValue} onChange={(event) => setMaValue(event.target.value)} onBlur={() => update({ ma: maValue })} /></label>
        {strategyOptions.map((item) => (
          <button key={item.value} type="button" className={item.value === activeStrategy ? "active" : ""} onClick={() => update({ strategy: item.value })}>
            {item.label}
          </button>
        ))}
        {indicatorOptions.map((item) => (
          <button key={item} type="button" className={indicators.includes(item) ? "active" : ""} onClick={() => toggleIndicator(item)}>
            {item.toUpperCase()}
          </button>
        ))}
        <button type="button" className="resetKlineButton" onClick={resetKlineLayout}>重置指标</button>
      </div>
    </div>
  );
}

function periodLabel(value: string): string {
  return {
    "1m": "1分",
    "5m": "5分",
    "15m": "15分",
    "30m": "30分",
    "60m": "60分",
    day: "日K",
    week: "周K",
    month: "月K",
    year: "年K",
  }[value] ?? "日K";
}
