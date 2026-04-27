"use client";

import { useState } from "react";

export function RunSampleButton() {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  async function runSample() {
    setPending(true);
    setMessage("");
    try {
      const response = await fetch("/api/paper/run-sample", { method: "POST" });
      if (response.status === 409) {
        setMessage("运行被拦截：手动停止已开启");
        return;
      }
      if (!response.ok) throw new Error("run failed");
      const data = await response.json();
      setMessage(`已运行：${data.orders} 笔订单`);
      window.location.reload();
    } catch {
      setMessage("运行失败：确认后端 API 已启动");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="actionBox">
      <button className="primaryButton" disabled={pending} onClick={runSample}>
        {pending ? "运行中..." : "运行样例模拟盘"}
      </button>
      {message && <span>{message}</span>}
    </div>
  );
}
