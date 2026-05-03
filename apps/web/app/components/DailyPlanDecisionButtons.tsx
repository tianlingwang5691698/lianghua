"use client";

import { useState } from "react";

type DailyPlanAction = {
  symbol: string;
  name: string;
  action: string;
  strategy: string;
  reason: string;
};

export function DailyPlanDecisionButtons({ item, initialStatus }: { item: DailyPlanAction; initialStatus?: string }) {
  const [status, setStatus] = useState(initialStatus ?? "pending");
  const [pending, setPending] = useState(false);

  async function save(nextStatus: "confirmed" | "rejected") {
    setPending(true);
    try {
      const response = await fetch("/api/daily-plan/items", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ ...item, status: nextStatus, actor: "user" }),
      });
      if (!response.ok) throw new Error("save failed");
      const data = await response.json();
      setStatus(String(data.status ?? nextStatus));
    } catch {
      setStatus("save_failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <span className="planDecisionButtons">
      <button type="button" disabled={pending} onClick={() => save("confirmed")}>确认</button>
      <button type="button" disabled={pending} onClick={() => save("rejected")}>驳回</button>
      <em className={`planDecisionStatus ${status}`}>{statusLabel(status)}</em>
    </span>
  );
}

function statusLabel(status: string): string {
  if (status === "confirmed") return "已确认";
  if (status === "rejected") return "已驳回";
  if (status === "save_failed") return "保存失败";
  return "待处理";
}
