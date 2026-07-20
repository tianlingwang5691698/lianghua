"use client";

import { createContext, ReactNode, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { TradingChart } from "../components/TradingChart";
import { chartVisibleBarCount } from "./syncBudget";

type Bar = {
  symbol: string;
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  amount?: number | null;
  source?: string;
};

type LiveSnapshot = {
  source?: "tencent" | "cache";
  error?: string | null;
  near_threshold_pct?: number;
  board_latest: number | null;
  breadth?: { up_pct: number; down_pct: number; total: number };
  members: {
    symbol: string;
    latest: number | null;
    change_pct: number | null;
    status?: MemberRow["status"];
    signal_now?: boolean;
    breakdown_now?: boolean;
    last_breakout_at?: string | null;
    last_breakout_price?: number | null;
    last_breakout_confirmed?: boolean;
    last_confirmed_breakout_at?: string | null;
    last_confirmed_breakout_price?: number | null;
    last_breakout_mas?: number[];
    last_breakdown_at?: string | null;
    last_breakdown_price?: number | null;
    last_breakdown_confirmed?: boolean;
    last_confirmed_breakdown_at?: string | null;
    last_confirmed_breakdown_price?: number | null;
    last_breakdown_mas?: number[];
    last_cross_at?: string | null;
    last_cross_price?: number | null;
  }[];
  quote_time: string | null;
  quoted_members: number;
  tracked_members: number;
  tracked_groups?: number;
  universe_quoted_members?: number;
  universe_tracked_members?: number;
  alerts?: RealtimeAlert[];
  quote_cache?: {
    mode?: string;
    focus_seconds?: number;
    background_seconds?: number;
    failure_count?: number;
    backoff_seconds?: number;
  };
};

type RealtimeAlert = {
  id: string;
  alert_type: "cross" | "confirm" | "near";
  entity_type: "stock" | "board";
  board_code: string;
  board_name: string;
  symbol: string;
  name: string;
  period: string;
  direction: "breakout" | "breakdown";
  ma_window: number;
  ma_value?: number | null;
  distance_pct?: number | null;
  trend_confirmed?: boolean;
  confirmation_kind?: "trend" | "rebound" | "pullback" | "pending" | "failed" | null;
  time: string | null;
  price: number | null;
  board_context_ok: boolean;
  board_trend: "up" | "down" | "mixed";
  board_near_ma: boolean;
  breadth_pct: number;
  board_distance_pct: number;
};

type MemberRow = {
  symbol: string;
  name: string;
  latest?: number | null;
  change_pct?: number | null;
  bars: number;
  status: "breakout" | "breakdown" | "above" | "near" | "below" | "missing";
  distance_pct?: number | null;
  volume_ratio: number;
  signal_now: boolean;
  breakdown_now: boolean;
  last_breakout_at?: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  last_confirmed_breakout_at?: string | null;
  last_confirmed_breakout_price?: number | null;
  last_breakout_mas?: number[];
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_confirmed_breakdown_at?: string | null;
  last_confirmed_breakdown_price?: number | null;
  last_breakdown_mas?: number[];
  last_cross_direction?: "breakout" | "breakdown" | null;
  last_cross_at?: string | null;
  last_cross_price?: number | null;
  is_leading: boolean;
  is_historical_leader: boolean;
  lead_bars: number;
  board_breakout_at?: string | null;
  excess_return_pct: number;
  strength_rank?: number | null;
  strength_score?: number;
};

const LiveContext = createContext<{ snapshot: LiveSnapshot | null; failed: boolean }>({ snapshot: null, failed: false });

export function SectorLiveProvider({ children, code, longMa, period, shortMa }: { children: ReactNode; code: string; longMa: number; period: string; shortMa: number }) {
  const router = useRouter();
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!code) return;
    let active = true;
    let timer: number | undefined;
    let controller: AbortController | null = null;
    async function poll() {
      if (!active) return;
      if (document.visibilityState !== "visible") {
        timer = window.setTimeout(() => void poll(), 3000);
        return;
      }
      controller = new AbortController();
      try {
        const response = await fetch(`/api/sector-tracker/live?code=${encodeURIComponent(code)}&period=${encodeURIComponent(period)}&short_ma=${shortMa}&long_ma=${longMa}`, {
          cache: "no-store",
          signal: controller.signal,
        });
        if (!response.ok) throw new Error("实时行情失败");
        const payload = await response.json() as LiveSnapshot;
        if (active) {
          setSnapshot(payload);
          setFailed(false);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (active) setFailed(true);
      } finally {
        controller = null;
        if (active) timer = window.setTimeout(() => void poll(), 3000);
      }
    }
    void poll();
    return () => {
      active = false;
      controller?.abort();
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [code, longMa, period, shortMa]);

  useEffect(() => {
    const timer = window.setInterval(() => router.refresh(), 30000);
    return () => window.clearInterval(timer);
  }, [router]);

  return <LiveContext.Provider value={{ snapshot, failed }}>{children}</LiveContext.Provider>;
}

export function SectorLiveChart({
  bars: initialBars,
  boardSource,
  code,
  longMa,
  markers,
  name,
  period,
  shortMa,
  stockSymbol,
}: {
  bars: Bar[];
  boardSource?: string;
  code: string;
  longMa: number;
  markers: { time: string; side: "buy" | "sell"; text: string; detail?: string; kind?: "ma_cross"; maWindow?: number }[];
  name: string;
  period: string;
  shortMa: number;
  stockSymbol?: string;
}) {
  const { snapshot, failed } = useContext(LiveContext);
  const [bars, setBars] = useState(initialBars);

  useEffect(() => setBars((current) => mergeHistory(initialBars, current)), [initialBars]);
  useEffect(() => {
    if (!snapshot?.quote_time) return;
    const latest = stockSymbol
      ? snapshot.members.find((row) => row.symbol === stockSymbol)?.latest
      : boardSource === "member_equal_weight" ? snapshot.board_latest : null;
    if (latest == null) return;
    setBars((current) => upsertLiveBar(current, code, snapshot.quote_time!, latest, period));
  }, [boardSource, code, period, snapshot, stockSymbol]);

  const liveLabel = liveFeedLabel(snapshot, failed, `${snapshot?.quoted_members ?? 0}/${snapshot?.tracked_members ?? 0}只`);

  return (
    <>
      <div className="panelTitle">
        <h2>{name} {periodLabel(period)}K线</h2>
        <span>
          {code || "NO DATA"} · {bars.length} BARS{boardSource === "member_equal_weight" ? " · 成分股等权合成" : ""}
          <b className={`sectorLiveTick ${failed ? "failed" : ""}`}>{liveLabel}</b>
        </span>
      </div>
      {bars.length ? (
        <TradingChart
          bars={bars}
          indicators={["ma", "volume"]}
          initialVisibleBars={chartVisibleBarCount(period)}
          maWindows={[shortMa, longMa]}
          markers={markers}
        />
      ) : (
        <div className="sectorEmpty sectorChartEmpty">该板块尚无{periodLabel(period)}缓存，同步后再查看。</div>
      )}
    </>
  );
}

export function SectorLiveMemberRows({
  code,
  members,
  positions,
  query,
  selectedSymbol,
  shortMa,
  longMa,
  period,
}: {
  code: string;
  members: MemberRow[];
  positions: { symbol: string; quantity: number }[];
  query: string;
  selectedSymbol: string;
  shortMa: number;
  longMa: number;
  period: string;
}) {
  const { snapshot } = useContext(LiveContext);
  const liveBySymbol = useMemo(() => new Map((snapshot?.members ?? []).map((row) => [row.symbol, row])), [snapshot]);
  const positionBySymbol = useMemo(() => new Map(positions.map((row) => [row.symbol, row.quantity])), [positions]);

  return members.map((row) => {
    const live = liveBySymbol.get(row.symbol);
    const latest = live?.latest ?? row.latest;
    const changePct = live?.change_pct ?? row.change_pct;
    const liveRow: MemberRow = live ? {
      ...row,
      status: live.status ?? row.status,
      signal_now: live.signal_now ?? row.signal_now,
      breakdown_now: live.breakdown_now ?? row.breakdown_now,
      last_breakout_at: live.last_breakout_at ?? row.last_breakout_at,
      last_breakout_price: live.last_breakout_price ?? row.last_breakout_price,
      last_breakout_confirmed: live.last_breakout_confirmed ?? row.last_breakout_confirmed,
      last_confirmed_breakout_at: live.last_confirmed_breakout_at ?? row.last_confirmed_breakout_at,
      last_confirmed_breakout_price: live.last_confirmed_breakout_price ?? row.last_confirmed_breakout_price,
      last_breakout_mas: live.last_breakout_mas ?? row.last_breakout_mas,
      last_breakdown_at: live.last_breakdown_at ?? row.last_breakdown_at,
      last_breakdown_price: live.last_breakdown_price ?? row.last_breakdown_price,
      last_breakdown_confirmed: live.last_breakdown_confirmed ?? row.last_breakdown_confirmed,
      last_confirmed_breakdown_at: live.last_confirmed_breakdown_at ?? row.last_confirmed_breakdown_at,
      last_confirmed_breakdown_price: live.last_confirmed_breakdown_price ?? row.last_confirmed_breakdown_price,
      last_breakdown_mas: live.last_breakdown_mas ?? row.last_breakdown_mas,
      last_cross_at: live.last_cross_at ?? row.last_cross_at,
      last_cross_price: live.last_cross_price ?? row.last_cross_price,
    } : row;
    return (
      <tr key={row.symbol} className={`${row.symbol === selectedSymbol ? "selectedMemberRow" : ""} ${row.is_leading || row.is_historical_leader ? "leadingMemberRow" : ""}`}>
        <td><a href={memberDetailHref(row, code, query, shortMa, longMa, period)}><strong>{row.strength_rank ? `#${row.strength_rank} ${row.name}` : row.name}</strong><small>{row.symbol} · 强度{row.strength_score?.toFixed(1) ?? "--"} · {number(latest)}</small></a></td>
        <td>{memberSignalCompact(liveRow)}</td>
        <td>{signed(row.distance_pct)}</td>
        <td className={(changePct ?? 0) >= 0 ? "upText" : "downText"}>{signed(changePct)}</td>
        <td>{positionBySymbol.get(row.symbol) ? `${positionBySymbol.get(row.symbol)}股` : "--"}</td>
      </tr>
    );
  });
}

export function SectorRealtimeAlerts({ longMa, period, shortMa }: { longMa: number; period: string; shortMa: number }) {
  const { snapshot, failed } = useContext(LiveContext);
  const [history, setHistory] = useState<RealtimeAlert[]>([]);
  const [notificationsEnabled, setNotificationsEnabled] = useState(false);
  const seenAlertIds = useRef(new Set<string>());

  useEffect(() => {
    try {
      const saved = JSON.parse(window.localStorage.getItem("sector-realtime-alerts-v2") ?? "[]") as RealtimeAlert[];
      seenAlertIds.current = new Set(saved.map((row) => row.id));
      setHistory(saved.slice(0, 100));
      setNotificationsEnabled(window.localStorage.getItem("sector-alert-notifications") === "on");
    } catch {
      setHistory([]);
    }
  }, []);

  useEffect(() => {
    const incoming = snapshot?.alerts ?? [];
    if (!incoming.length) return;
    const fresh = incoming.filter((row) => !seenAlertIds.current.has(row.id));
    if (!fresh.length) return;
    fresh.forEach((row) => seenAlertIds.current.add(row.id));
    setHistory((current) => {
      const merged = [...fresh, ...current].filter((row, index, rows) => rows.findIndex((item) => item.id === row.id) === index).slice(0, 100);
      window.localStorage.setItem("sector-realtime-alerts-v2", JSON.stringify(merged));
      return merged;
    });
    if (notificationsEnabled) notify(fresh[0], shortMa, longMa);
  }, [longMa, notificationsEnabled, shortMa, snapshot?.alerts]);

  async function enableNotifications() {
    setNotificationsEnabled(true);
    window.localStorage.setItem("sector-alert-notifications", "on");
    if ("Notification" in window && Notification.permission === "default") {
      await Notification.requestPermission();
    }
    playAlertSound("breakout");
  }

  const rows = history.filter((row) => row.period === period).slice(0, 12);
  return (
    <section className="terminalPanel sectorRealtimeAlerts">
      <div className="panelTitle">
        <h2>国联自选板块·均线预警</h2>
        <span>
          {liveFeedLabel(snapshot, failed, `${snapshot?.tracked_groups ?? 0}个板块 · ${snapshot?.universe_quoted_members ?? 0}/${snapshot?.universe_tracked_members ?? 0}只个股`)}
          <button type="button" onClick={enableNotifications}>{notificationsEnabled ? "声音/桌面提醒已开" : "开启声音/桌面提醒"}</button>
        </span>
      </div>
      {rows.length ? <div className="sectorRealtimeAlertGrid">
        {rows.map((row) => (
          <a key={row.id} href={alertHref(row, shortMa, longMa)} className={`${row.direction} ${row.alert_type} ${row.entity_type}`}>
            <strong>{alertTitle(row, shortMa, longMa)} · {row.name}</strong>
            <span>{row.entity_type === "board" ? "板块" : row.board_name} · {periodLabel(row.period)} · {eventDateTime(row.time)}</span>
            <span>现价 {number(row.price)} · MA{row.ma_window} {number(row.ma_value)} · 距离 {signed(row.distance_pct)}</span>
            <small className={row.board_context_ok ? "confirmed" : "watch"}>{alertContext(row)} · 同向{row.breadth_pct.toFixed(1)}% · 板块距MA {signed(row.board_distance_pct)}</small>
          </a>
        ))}
      </div> : <div className="sectorRealtimeEmpty">等待{periodLabel(period)}板块或个股接近/穿越MA{shortMa}、MA{longMa}。接近阈值±{snapshot?.near_threshold_pct ?? 1.5}%，且距离必须正在缩小。</div>}
    </section>
  );
}

function mergeHistory(initial: Bar[], current: Bar[]): Bar[] {
  const initialLast = initial.at(-1)?.trade_date ?? "";
  return [...initial, ...current.filter((row) => row.trade_date > initialLast)];
}

function upsertLiveBar(rows: Bar[], symbol: string, quoteTime: string, latest: number, period: string): Bar[] {
  const tradeDate = periodBucket(quoteTime, period);
  if (!tradeDate) return rows;
  const last = rows.at(-1);
  if (last && tradeDate < last.trade_date) return rows;
  if (last?.trade_date === tradeDate) {
    return [...rows.slice(0, -1), { ...last, high: Math.max(last.high, latest), low: Math.min(last.low, latest), close: latest }];
  }
  return [...rows, { symbol, trade_date: tradeDate, open: latest, high: latest, low: latest, close: latest, volume: 0, amount: 0 }];
}

function periodBucket(value: string, period: string): string | null {
  const match = value.match(/^(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})/);
  if (!match) return null;
  const date = match[1];
  if (period === "day") return date;
  const size = Number(period.replace("m", ""));
  const clock = Number(match[2]) * 60 + Number(match[3]);
  const sessionStart = clock >= 780 ? 780 : 570;
  const sessionEnd = clock >= 780 ? 900 : 690;
  if (clock < 570 || (clock > 690 && clock < 780)) return null;
  const elapsed = Math.max(1, Math.min(clock, sessionEnd) - sessionStart);
  const minutes = Math.min(sessionEnd, sessionStart + Math.ceil(elapsed / size) * size);
  const hour = String(Math.floor(minutes / 60)).padStart(2, "0");
  const minute = String(minutes % 60).padStart(2, "0");
  return `${date} ${hour}:${minute}:00`;
}

function shortTime(value: string): string {
  return value.length >= 19 ? value.slice(5, 19) : value;
}

function eventDateTime(value: string | null | undefined): string {
  return value ? value.slice(0, 16) : "--";
}

function statusLabel(status: MemberRow["status"]): string {
  return { breakout: "双线上确认", breakdown: "双线下确认", above: "双线上", near: "临近", below: "双线下", missing: "待缓存" }[status];
}

function memberSignalCompact(row: MemberRow) {
  if (row.signal_now) return <span className="memberSignalCell breakout"><b>向上突破</b><small>{eventDateTime(row.last_breakout_at)}</small></span>;
  if (row.breakdown_now) return <span className="memberSignalCell breakdown"><b>向下跌破</b><small>{eventDateTime(row.last_breakdown_at)}</small></span>;
  if (row.last_cross_direction === "breakout") return <span className="memberSignalCell breakout"><b>最近向上</b><small>{eventDateTime(row.last_cross_at)}</small></span>;
  if (row.last_cross_direction === "breakdown") return <span className="memberSignalCell breakdown"><b>最近向下</b><small>{eventDateTime(row.last_cross_at)}</small></span>;
  return <span className={`sectorState ${row.status}`}>{statusLabel(row.status)}</span>;
}

function memberDetailHref(row: MemberRow, code: string, query: string, shortMa: number, longMa: number, period: string): string {
  const params = new URLSearchParams({ code, symbol: row.symbol, name: row.name, period, short_ma: String(shortMa), long_ma: String(longMa) });
  if (query) params.set("q", query);
  return `/sector-tracker?${params.toString()}`;
}

function alertHref(row: RealtimeAlert, shortMa: number, longMa: number): string {
  if (row.entity_type === "board") {
    const params = new URLSearchParams({ code: row.board_code, period: row.period, short_ma: String(shortMa), long_ma: String(longMa) });
    return `/sector-tracker?${params.toString()}`;
  }
  const params = new URLSearchParams({
    code: row.board_code,
    symbol: row.symbol,
    name: row.name,
    period: row.period,
    short_ma: String(shortMa),
    long_ma: String(longMa),
  });
  return `/sector-tracker?${params.toString()}`;
}

function notify(row: RealtimeAlert, shortMa: number, longMa: number) {
  playAlertSound(row.direction);
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  new Notification(`${alertTitle(row, shortMa, longMa)} · ${row.name}`, {
    body: `${row.entity_type === "board" ? "板块" : row.board_name} ${periodLabel(row.period)} · 现价${number(row.price)} · 距MA ${signed(row.distance_pct)}`,
    tag: row.id,
  });
}

function alertTitle(row: RealtimeAlert, shortMa: number, longMa: number): string {
  const ma = `MA${row.ma_window || `${shortMa}/${longMa}`}`;
  if (row.alert_type === "near") return `接近 ${ma} · ${row.direction === "breakout" ? "向上关注" : "向下关注"}`;
  if (row.alert_type === "confirm") return `${row.direction === "breakout" ? "反抽确认" : "跌破确认"} ${ma}`;
  if (row.trend_confirmed === false) return `${row.direction === "breakout" ? "向上穿越" : "向下穿越"} ${ma} · ${row.direction === "breakout" ? "反抽未确认" : "回踩未确认"}`;
  return `${row.direction === "breakout" ? "向上突破" : "向下跌破"} ${ma}`;
}

function alertContext(row: RealtimeAlert): string {
  if (row.alert_type === "confirm") return row.direction === "breakout" ? "下一根K线收盘仍站在均线上方" : "下一根K线收盘仍站在均线下方";
  if (row.alert_type === "cross" && row.trend_confirmed === false) return "突破前趋势不一致，仅作穿越观察";
  if (row.entity_type === "board") return row.board_context_ok ? "板块趋势与广度确认" : "板块自身异动";
  return row.board_context_ok ? "板块趋势已确认" : "个股先动，板块未确认";
}

function liveFeedLabel(snapshot: LiveSnapshot | null, failed: boolean, scope: string): string {
  if (failed || snapshot?.error) return `腾讯行情暂不可用 · ${scope}`;
  if (!snapshot?.quote_time) return `腾讯共享行情连接中 · ${scope}`;
  const state = isChinaTradingSession() ? "交易中" : "休市/最后行情";
  const focusSeconds = snapshot.quote_cache?.focus_seconds ?? 3;
  const source = snapshot.source === "tencent" ? `腾讯共享${focusSeconds}秒行情` : "缓存行情";
  return `${source} · ${shortTime(snapshot.quote_time)} · ${state} · ${scope} · 非交易所推送`;
}

function isChinaTradingSession(): boolean {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Shanghai",
    weekday: "short",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date());
  const value = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  if (value.weekday === "Sat" || value.weekday === "Sun") return false;
  const minutes = Number(value.hour) * 60 + Number(value.minute);
  return (minutes >= 570 && minutes <= 690) || (minutes >= 780 && minutes <= 900);
}

function playAlertSound(direction: RealtimeAlert["direction"]) {
  try {
    const audio = new AudioContext();
    const oscillator = audio.createOscillator();
    const gain = audio.createGain();
    oscillator.frequency.value = direction === "breakout" ? 880 : 440;
    gain.gain.setValueAtTime(0.08, audio.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.28);
    oscillator.connect(gain);
    gain.connect(audio.destination);
    oscillator.start();
    oscillator.stop(audio.currentTime + 0.28);
    window.setTimeout(() => void audio.close(), 400);
  } catch {
    // Browser audio permission may still be unavailable.
  }
}

function periodLabel(period: string): string {
  return period === "day" ? "日线" : period.replace("m", "分钟");
}

function signed(value: number | null | undefined): string {
  if (value == null) return "--";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

function number(value: number | null | undefined): string {
  return value == null ? "--" : value.toFixed(2);
}
