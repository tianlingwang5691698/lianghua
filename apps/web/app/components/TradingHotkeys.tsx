"use client";

import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

type TradingHotkeysProps = {
  activeSymbol: string;
};

const shortcuts = [
  ["D", "日K"],
  ["W", "周K"],
  ["M", "月K"],
  ["Y", "年K"],
  ["3", "30分"],
  ["6", "60分"],
  ["I", "沪深"],
  ["B", "板块"],
  ["F", "自选"],
  ["O", "盘口"],
  ["T", "下单"],
  ["R", "风控"],
];

const keyMap: Record<string, Record<string, string>> = {
  d: { period: "day" },
  w: { period: "week" },
  m: { period: "month" },
  y: { period: "year" },
  "3": { period: "30m" },
  "6": { period: "60m" },
  i: { view: "hushen" },
  b: { view: "sector" },
  f: { view: "focus" },
  o: { rail: "book" },
  t: { rail: "ticket" },
  r: { rail: "risk" },
  q: { rail: "qmt" },
};

export function TradingHotkeys({ activeSymbol }: TradingHotkeysProps) {
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target?.closest("input, textarea, select, [contenteditable='true']")) return;
      const next = keyMap[event.key.toLowerCase()];
      if (!next) return;
      event.preventDefault();
      const params = new URLSearchParams(searchParams.toString());
      params.set("symbol", activeSymbol);
      for (const [key, value] of Object.entries(next)) params.set(key, value);
      router.replace(`/trading?${params.toString()}`, { scroll: false });
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeSymbol, router, searchParams]);

  return (
    <section className="hotkeyBar" aria-label="操盘快捷键">
      <strong>HOTKEY</strong>
      {shortcuts.map(([key, label]) => (
        <span key={key}><kbd>{key}</kbd>{label}</span>
      ))}
      <span><kbd>Q</kbd>QMT</span>
    </section>
  );
}
