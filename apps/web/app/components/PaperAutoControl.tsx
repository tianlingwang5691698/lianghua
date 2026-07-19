"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type AutoEvent = {
  id: string;
  order_id: number | null;
  symbol: string;
  name: string;
  board_name: string;
  side: "buy" | "sell";
  quantity: number;
  price: number;
  signal_time: string;
  status: string;
  message: string;
  created_at: string;
};

type AutoStatus = {
  enabled: boolean;
  state: string;
  period: string;
  short_ma: number;
  long_ma: number;
  poll_seconds: number;
  initial_cash: number;
  order_amount: number;
  max_positions: number;
  max_positions_per_board: number;
  last_poll_at: string | null;
  last_market_time: string | null;
  last_error: string | null;
  mobile_notify_enabled: boolean;
  mobile_notify_configured: boolean;
  last_mobile_status: string | null;
  events: AutoEvent[];
};

const EMPTY_STATUS: AutoStatus = {
  enabled: false,
  state: "loading",
  period: "5m",
  short_ma: 77,
  long_ma: 99,
  poll_seconds: 5,
  initial_cash: 10_000_000,
  order_amount: 100_000,
  max_positions: 100,
  max_positions_per_board: 3,
  last_poll_at: null,
  last_market_time: null,
  last_error: null,
  mobile_notify_enabled: false,
  mobile_notify_configured: false,
  last_mobile_status: null,
  events: [],
};

export function PaperAutoControl() {
  const [status, setStatus] = useState<AutoStatus>(EMPTY_STATUS);
  const [pending, setPending] = useState(false);
  const [notificationsEnabled, setNotificationsEnabled] = useState(false);
  const seenIds = useRef(new Set<string>());
  const initialized = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/api/paper/auto/status", { cache: "no-store" });
      if (!response.ok) throw new Error("status failed");
      const next = await response.json() as AutoStatus;
      if (!initialized.current) {
        next.events.forEach((event) => seenIds.current.add(event.id));
        initialized.current = true;
      } else {
        const fresh = next.events.filter((event) => !seenIds.current.has(event.id));
        fresh.forEach((event) => seenIds.current.add(event.id));
        if (notificationsEnabled) fresh.filter((event) => event.status !== "skipped").forEach(notifyTrade);
      }
      setStatus(next);
    } catch {
      setStatus((current) => ({ ...current, state: "error", last_error: "后端状态不可用" }));
    }
  }, [notificationsEnabled]);

  useEffect(() => {
    setNotificationsEnabled(window.localStorage.getItem("paper-auto-notifications") === "on");
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function toggleAuto() {
    setPending(true);
    try {
      const response = await fetch("/api/paper/auto/control", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ enabled: !status.enabled }),
      });
      if (!response.ok) throw new Error("control failed");
      setStatus(await response.json() as AutoStatus);
    } catch {
      setStatus((current) => ({ ...current, state: "error", last_error: "自动交易开关请求失败" }));
    } finally {
      setPending(false);
    }
  }

  async function enableNotifications() {
    setNotificationsEnabled(true);
    window.localStorage.setItem("paper-auto-notifications", "on");
    if ("Notification" in window && Notification.permission === "default") {
      await Notification.requestPermission();
    }
    playTradeSound("buy");
  }

  const latest = status.events[0];
  return (
    <section className={`paperAutoBar ${status.enabled ? "enabled" : "disabled"}`}>
      <div className="paperAutoState">
        <strong>5分钟自动虚拟交易</strong>
        <span className={status.state === "error" || status.state === "blocked" ? "downText" : status.enabled ? "upText" : "mutedText"}>
          {autoStateLabel(status)}
        </span>
      </div>
      <div className="paperAutoRule">
        MA{status.short_ma}/{status.long_ma} · ATR接近1.5%–3.5% · 广度≥55% · 单板块≤{status.max_positions_per_board}只
        <b className={status.mobile_notify_enabled && status.mobile_notify_configured ? "upText" : "mutedText"}>
          {status.mobile_notify_enabled && status.mobile_notify_configured ? "微信提醒已开启" : "微信提醒未开启"}
        </b>
      </div>
      <div className="paperAutoLatest">
        {latest ? (
          <>
            <strong className={latest.side === "buy" ? "upText" : "downText"}>{latest.side === "buy" ? "买入" : "卖出"} {latest.name || latest.symbol}</strong>
            <span>{latest.signal_time?.slice(5, 16)} · {latest.price?.toFixed(2)} · {eventStatusLabel(latest.status)}</span>
          </>
        ) : <span>等待下一根已完成5分钟K线信号</span>}
      </div>
      <div className="paperAutoActions">
        <button type="button" onClick={toggleAuto} disabled={pending}>{pending ? "处理中" : status.enabled ? "关闭自动交易" : "开启自动交易"}</button>
        <button type="button" onClick={enableNotifications}>{notificationsEnabled ? "桌面提醒已开" : "开启桌面提醒"}</button>
      </div>
    </section>
  );
}

function autoStateLabel(status: AutoStatus): string {
  if (!status.enabled) return "已关闭";
  if (status.state === "market_closed") return "休市等待";
  if (status.state === "blocked") return "手动停止已拦截";
  if (status.state === "error") return `异常：${status.last_error ?? "未知错误"}`;
  if (status.state === "watching") return "自动监控中";
  return "启动中";
}

function eventStatusLabel(status: string): string {
  if (status === "filled") return "已成交";
  if (status === "rejected") return "已拒单";
  if (status === "skipped") return "已跳过";
  return status;
}

function notifyTrade(event: AutoEvent) {
  playTradeSound(event.side);
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  new Notification(`虚拟盘${event.side === "buy" ? "买入" : "卖出"} · ${event.name || event.symbol}`, {
    body: `${event.board_name} · ${event.signal_time?.slice(0, 16)} · ${event.quantity}股 @ ${event.price?.toFixed(2)} · ${eventStatusLabel(event.status)}`,
    tag: `paper-auto-${event.id}`,
  });
}

function playTradeSound(side: "buy" | "sell") {
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return;
  const context = new AudioContextClass();
  const oscillator = context.createOscillator();
  const gain = context.createGain();
  oscillator.frequency.value = side === "buy" ? 880 : 440;
  gain.gain.setValueAtTime(0.08, context.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.001, context.currentTime + 0.22);
  oscillator.connect(gain);
  gain.connect(context.destination);
  oscillator.start();
  oscillator.stop(context.currentTime + 0.22);
  oscillator.onended = () => void context.close();
}

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}
