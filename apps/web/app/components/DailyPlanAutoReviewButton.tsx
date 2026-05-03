"use client";

import { useState } from "react";

export function DailyPlanAutoReviewButton() {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  async function run() {
    setPending(true);
    setMessage("");
    try {
      const response = await fetch("/api/daily-plan/auto-review", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ actor: "user" }),
      });
      if (!response.ok) throw new Error("auto review failed");
      const data = await response.json();
      setMessage(`已复盘 ${data.reviewed} 条，跳过 ${data.skipped} 条`);
      window.location.reload();
    } catch {
      setMessage("自动复盘失败");
    } finally {
      setPending(false);
    }
  }

  return (
    <span className="planAutoReview">
      <button type="button" disabled={pending} onClick={run}>{pending ? "复盘中" : "自动复盘次日涨跌"}</button>
      {message && <em>{message}</em>}
    </span>
  );
}
