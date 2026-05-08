"use client";

import { useState } from "react";

type DailyPlanAction = {
  symbol: string;
  name: string;
  action: string;
  strategy: string;
  reason: string;
};

type SavedPlanState = {
  status?: string;
  execution_status?: string;
  outcome_status?: string;
};

export function DailyPlanDecisionButtons({ item, initialState }: { item: DailyPlanAction; initialState?: SavedPlanState }) {
  const [status, setStatus] = useState(initialState?.status ?? "pending");
  const [executionStatus, setExecutionStatus] = useState(initialState?.execution_status ?? "unreviewed");
  const [outcomeStatus, setOutcomeStatus] = useState(initialState?.outcome_status ?? "unreviewed");
  const [pending, setPending] = useState(false);
  const chaseRiskOnly = item.action === "30m追高风险";

  async function save(payload: Partial<SavedPlanState>) {
    setPending(true);
    try {
      const response = await fetch("/api/daily-plan/items", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ ...item, status, ...payload, actor: "user" }),
      });
      if (!response.ok) throw new Error("save failed");
      const data = await response.json();
      setStatus(String(data.status ?? status));
      setExecutionStatus(String(data.execution_status ?? executionStatus));
      setOutcomeStatus(String(data.outcome_status ?? outcomeStatus));
    } catch {
      setStatus("save_failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <span className="planDecisionButtons">
      {!chaseRiskOnly && <button type="button" disabled={pending} onClick={() => save({ status: "confirmed" })}>确认</button>}
      <button type="button" disabled={pending} onClick={() => save({ status: "rejected" })}>驳回</button>
      {!chaseRiskOnly && <button type="button" disabled={pending} onClick={() => save({ execution_status: "executed" })}>已执行</button>}
      {!chaseRiskOnly && <button type="button" disabled={pending} onClick={() => save({ execution_status: "not_executed", outcome_status: "skipped" })}>未执行</button>}
      {!chaseRiskOnly && <button type="button" disabled={pending} onClick={() => save({ outcome_status: "hit" })}>命中</button>}
      {!chaseRiskOnly && <button type="button" disabled={pending} onClick={() => save({ outcome_status: "miss" })}>未中</button>}
      {chaseRiskOnly && <em className="planDecisionStatus pending">观察中</em>}
      <em className={`planDecisionStatus ${status}`}>{statusLabel(status)}</em>
      <em className={`planDecisionStatus ${outcomeStatus}`}>{outcomeLabel(executionStatus, outcomeStatus)}</em>
    </span>
  );
}

function statusLabel(status: string): string {
  if (status === "confirmed") return "已确认";
  if (status === "rejected") return "已驳回";
  if (status === "save_failed") return "保存失败";
  return "待处理";
}

function outcomeLabel(executionStatus: string, outcomeStatus: string): string {
  if (outcomeStatus === "hit") return "命中";
  if (outcomeStatus === "miss") return "未中";
  if (outcomeStatus === "skipped" || executionStatus === "not_executed") return "未执行";
  if (executionStatus === "executed") return "已执行";
  return "待复盘";
}
