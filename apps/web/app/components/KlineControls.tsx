"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

type KlineControlsProps = {
  activeSymbol: string;
  activePeriod: string;
  maQuery: string;
  indicators: string[];
};

const periods = ["1m", "5m", "15m", "30m", "60m", "day", "week", "month", "year"];
const indicatorOptions = ["ma", "boll", "macd", "volume"];

export function KlineControls({ activeSymbol, activePeriod, maQuery, indicators }: KlineControlsProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [maValue, setMaValue] = useState(maQuery);

  useEffect(() => {
    setMaValue(maQuery);
  }, [maQuery]);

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

  return (
    <div className="klineControls">
      <div className="periodTabs">
        {periods.map((period) => (
          <button key={period} type="button" className={period === activePeriod ? "active" : ""} onClick={() => update({ period })}>
            {periodLabel(period)}
          </button>
        ))}
      </div>
      <div className="indicatorControls">
        <label>均线<input value={maValue} onChange={(event) => setMaValue(event.target.value)} onBlur={() => update({ ma: maValue })} /></label>
        {indicatorOptions.map((item) => (
          <button key={item} type="button" className={indicators.includes(item) ? "active" : ""} onClick={() => toggleIndicator(item)}>
            {item.toUpperCase()}
          </button>
        ))}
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
