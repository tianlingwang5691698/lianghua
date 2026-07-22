"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  playNotificationSound,
  setDesktopNotificationSoundsEnabled,
  subscribeDesktopNotificationSounds,
} from "./notificationSounds";
import { enqueueTradeVoice, stopTradeVoice } from "./tradeVoice";

type AutoEvent = {
  id: string;
  order_id: number | null;
  symbol: string;
  name: string;
  board_name: string;
  period: string;
  side: "buy" | "sell";
  quantity: number;
  price: number;
  signal_time: string;
  entry_strategy?: string | null;
  entry_variant?: string | null;
  leader_score?: number | null;
  leader_rank?: number | null;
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
  weekly_watch: { board_code: string; board_name: string; ma_window: number; distance_pct: number }[];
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
  max_positions_per_board: 6,
  last_poll_at: null,
  last_market_time: null,
  last_error: null,
  mobile_notify_enabled: false,
  mobile_notify_configured: false,
  last_mobile_status: null,
  weekly_watch: [],
  events: [],
};

export function PaperAutoControl() {
  const [status, setStatus] = useState<AutoStatus>(EMPTY_STATUS);
  const [pending, setPending] = useState(false);
  const [mobilePending, setMobilePending] = useState(false);
  const [desktopNotificationsEnabled, setDesktopNotificationsEnabled] = useState(false);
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
        if (desktopNotificationsEnabled) {
          fresh.filter((event) => event.status !== "skipped").forEach(notifyTrade);
          fresh.filter((event) => event.status === "filled").forEach((event) => enqueueTradeVoice({
            kind: event.side,
            board_name: event.board_name,
            stock_name: event.name,
            price: event.price,
            event_time: event.created_at || event.signal_time,
            period: event.period,
          }));
        }
      }
      setStatus(next);
    } catch {
      setStatus((current) => ({ ...current, state: "error", last_error: "后端状态不可用" }));
    }
  }, [desktopNotificationsEnabled]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => subscribeDesktopNotificationSounds((enabled) => {
    setDesktopNotificationsEnabled(enabled);
    if (!enabled) stopTradeVoice();
  }), []);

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

  async function toggleDesktopNotifications() {
    if (desktopNotificationsEnabled) {
      setDesktopNotificationSoundsEnabled(false);
      return;
    }
    setDesktopNotificationSoundsEnabled(true);
    if ("Notification" in window && Notification.permission === "default") {
      await Notification.requestPermission();
    }
    playNotificationSound("buy");
  }

  async function toggleMobileNotifications() {
    setMobilePending(true);
    try {
      const response = await fetch("/api/paper/auto/notifications", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ enabled: !status.mobile_notify_enabled }),
      });
      if (!response.ok) throw new Error("notification control failed");
      setStatus(await response.json() as AutoStatus);
    } catch {
      setStatus((current) => ({ ...current, last_error: "微信提醒开关请求失败" }));
    } finally {
      setMobilePending(false);
    }
  }

  const latest = status.events[0];
  return (
    <section className={`paperAutoBar ${status.enabled ? "enabled" : "disabled"}`}>
      <div className="paperAutoState">
        <strong>双买点 · 5分退出</strong>
        <span className={status.state === "error" || status.state === "blocked" ? "downText" : status.enabled ? "upText" : "mutedText"}>
          {autoStateLabel(status)}
        </span>
      </div>
      <div className="paperAutoRule">
        买点1：周线回调+15分钟率先启动 · 买点2：15/30分钟双线上方，5分钟重新上穿、线上回踩再启动或早盘放量突破；重新上穿早盘多等一根5分钟K线，14:30后缩短确认，14:50后不再开仓；每笔10万元 · 龙头分≥45且强度前20% · 板块15/30分钟任一周期半数低于双线则停止 · 排除ST/*ST · T+1后5分钟跌破卖出
        <b className={status.weekly_watch.length ? "upText" : "mutedText"} title={status.weekly_watch.map((row) => `${row.board_name} MA${row.ma_window} ${row.distance_pct.toFixed(2)}%`).join(" · ")}>
          周线关注 {status.weekly_watch.length}个
        </b>
        <b className={status.mobile_notify_enabled && status.mobile_notify_configured ? "upText" : "mutedText"}>
          {!status.mobile_notify_configured ? "微信未配置" : status.mobile_notify_enabled ? "微信提醒已开启" : "微信提醒已停止"}
        </b>
      </div>
      <div className="paperAutoLatest">
        {latest ? (
          <>
            <strong className={latest.side === "buy" ? "upText" : "downText"}>{latest.side === "buy" ? "买入" : "卖出"} {stockLabel(latest.name, latest.symbol)}</strong>
            <span>{latest.period} · {entryVariantLabel(latest)} · {latest.signal_time?.slice(5, 16)} · {latest.price?.toFixed(2)}{latest.leader_score != null ? ` · 龙头${latest.leader_score.toFixed(1)}分` : ""} · {eventStatusLabel(latest)}</span>
          </>
        ) : <span>等待周线回调或分钟启动信号</span>}
      </div>
      <div className="paperAutoActions">
        <button type="button" onClick={toggleAuto} disabled={pending}>{pending ? "处理中" : status.enabled ? "关闭自动交易" : "开启自动交易"}</button>
        <button type="button" onClick={toggleDesktopNotifications}>
          {desktopNotificationsEnabled ? "关闭桌面语音" : "开启桌面语音"}
        </button>
        <button
          type="button"
          onClick={toggleMobileNotifications}
          disabled={mobilePending || !status.mobile_notify_configured}
        >
          {mobilePending ? "处理中" : !status.mobile_notify_configured ? "微信未配置" : status.mobile_notify_enabled ? "停止微信提醒" : "开启微信提醒"}
        </button>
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

function eventStatusLabel(event: Pick<AutoEvent, "status" | "message">): string {
  if (event.status === "filled") return "已成交";
  if (event.status === "rejected") return "已拒单";
  if (event.status === "skipped" && event.message === "t1_not_sellable") return "T+1当日不可卖";
  if (event.status === "skipped") return "已跳过";
  return event.status;
}

function entryVariantLabel(event: Pick<AutoEvent, "side" | "entry_strategy" | "entry_variant">): string {
  if (event.entry_variant === "opening_continuation_5m") return "早盘延续";
  if (event.entry_variant === "leader_retest_5m") return "回踩启动";
  if (event.entry_variant === "ma_reclaim_5m") return "重新上穿";
  if (event.entry_strategy === "weekly_pullback_15m_start") return "周线回调启动";
  return event.side === "sell" ? "5分钟跌破" : "策略确认";
}

function notifyTrade(event: AutoEvent) {
  playNotificationSound(event.side);
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  new Notification(`虚拟盘${event.side === "buy" ? "买入" : "卖出"} · ${stockLabel(event.name, event.symbol)}`, {
    body: `${event.board_name} · ${event.period} · ${event.signal_time?.slice(0, 16)}${event.leader_score != null ? ` · 龙头${event.leader_score.toFixed(1)}分` : ""} · ${event.quantity}股 @ ${event.price?.toFixed(2)} · ${eventStatusLabel(event)}`,
    tag: `paper-auto-${event.id}`,
  });
}

function stockLabel(name: string, symbol: string): string {
  const cleanName = name?.trim();
  return cleanName && cleanName !== symbol && cleanName !== symbol.split(".")[0]
    ? `${cleanName} · ${symbol}`
    : symbol;
}

function formatWan(value: number): string {
  return value >= 10_000 && value % 10_000 === 0 ? `${value / 10_000}万` : value.toLocaleString("zh-CN");
}
