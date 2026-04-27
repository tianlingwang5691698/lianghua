"use client";

import { useState } from "react";

type ManualStopButtonProps = {
  enabled: boolean;
};

export function ManualStopButton({ enabled }: ManualStopButtonProps) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  async function updateManualStop() {
    setPending(true);
    setMessage("");
    try {
      const response = await fetch("/api/risk/manual-stop", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ enabled: !enabled, actor: "dashboard" }),
      });
      if (!response.ok) throw new Error("manual stop update failed");
      setMessage(!enabled ? "已手动停止" : "已解除停止");
      window.location.reload();
    } catch {
      setMessage("操作失败：确认后端 API 已启动");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="actionBox compactAction">
      <button className="primaryButton" disabled={pending} onClick={updateManualStop}>
        {pending ? "处理中..." : enabled ? "解除手动停止" : "手动停止"}
      </button>
      {message && <span>{message}</span>}
    </div>
  );
}
