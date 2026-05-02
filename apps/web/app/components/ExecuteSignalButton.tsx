"use client";

import { useState } from "react";

type ExecuteSignalButtonProps = {
  symbol: string;
  period: string;
  strategy: string;
  strategyParams?: Record<string, string | number>;
};

export function ExecuteSignalButton({ symbol, period, strategy, strategyParams = {} }: ExecuteSignalButtonProps) {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  async function executeSignal() {
    setPending(true);
    setMessage("");
    try {
      const response = await fetch("/api/paper/execute-signal", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbol, period, strategy, ...strategyParams }),
      });
      const data = await response.json();
      if (response.status === 409) {
        setMessage("已拦截：手动停止开启");
        return;
      }
      if (!response.ok) throw new Error("execute failed");
      if (data.status === "no_signal") {
        setMessage("暂无可执行信号");
        return;
      }
      setMessage(`虚拟盘${data.status}：${data.side} ${data.quantity}`);
      window.location.reload();
    } catch {
      setMessage("执行失败：确认后端 API 已启动");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="actionBox compactAction">
      <button className="primaryButton" disabled={pending} onClick={executeSignal}>
        {pending ? "执行中..." : "执行最新策略信号"}
      </button>
      {message && <span>{message}</span>}
    </div>
  );
}
