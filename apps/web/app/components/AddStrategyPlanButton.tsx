"use client";

import { useState } from "react";

type AddStrategyPlanButtonProps = {
  symbol: string;
  name: string;
  strategy: string;
  strategyLabel: string;
  period: string;
  averageReturn: number;
  winRate: number;
  maxDrawdown: number;
};

export function AddStrategyPlanButton({ symbol, name, strategy, strategyLabel, period, averageReturn, winRate, maxDrawdown }: AddStrategyPlanButtonProps) {
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "failed">("idle");

  async function save() {
    setStatus("saving");
    try {
      const response = await fetch("/api/daily-plan/items", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          symbol,
          name,
          action: `${strategyLabel}观察`,
          strategy,
          reason: `${period}; avg=${pct(averageReturn)}; win=${pct(winRate)}; dd=${pct(maxDrawdown)}`,
          source: "strategy_compare",
          status: "confirmed",
          actor: "user",
        }),
      });
      if (!response.ok) throw new Error("save failed");
      setStatus("saved");
    } catch {
      setStatus("failed");
    }
  }

  return (
    <span className="addStrategyPlan">
      <button type="button" disabled={status === "saving"} onClick={save}>加入明日计划</button>
      <em>{statusLabel(status)}</em>
    </span>
  );
}

function pct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function statusLabel(status: string): string {
  if (status === "saving") return "保存中";
  if (status === "saved") return "已加入";
  if (status === "failed") return "保存失败";
  return "本地计划";
}
