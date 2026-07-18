"use client";

import { createContext, ReactNode, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { TradingChart } from "../components/TradingChart";

type Bar = {
  symbol: string;
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  amount?: number | null;
};

type LiveSnapshot = {
  board_latest: number | null;
  members: { symbol: string; latest: number | null; change_pct: number | null }[];
  quote_time: string | null;
  quoted_members: number;
  tracked_members: number;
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
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_cross_direction?: "breakout" | "breakdown" | null;
  last_cross_at?: string | null;
  last_cross_price?: number | null;
  is_leading: boolean;
  is_historical_leader: boolean;
  lead_bars: number;
  board_breakout_at?: string | null;
  excess_return_pct: number;
};

const LiveContext = createContext<{ snapshot: LiveSnapshot | null; failed: boolean }>({ snapshot: null, failed: false });

export function SectorLiveProvider({ children, code, period }: { children: ReactNode; code: string; period: string }) {
  const router = useRouter();
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!code) return;
    let active = true;
    async function poll() {
      if (document.visibilityState !== "visible") return;
      try {
        const response = await fetch(`/api/sector-tracker/live?code=${encodeURIComponent(code)}&period=${encodeURIComponent(period)}`, { cache: "no-store" });
        if (!response.ok) throw new Error("实时行情失败");
        const payload = await response.json() as LiveSnapshot;
        if (active) {
          setSnapshot(payload);
          setFailed(false);
        }
      } catch {
        if (active) setFailed(true);
      }
    }
    void poll();
    const timer = window.setInterval(() => void poll(), 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [code, period]);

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
}: {
  bars: Bar[];
  boardSource?: string;
  code: string;
  longMa: number;
  markers: { time: string; side: "buy" | "sell"; text: string }[];
  name: string;
  period: string;
  shortMa: number;
}) {
  const { snapshot, failed } = useContext(LiveContext);
  const [bars, setBars] = useState(initialBars);

  useEffect(() => setBars((current) => mergeHistory(initialBars, current)), [initialBars]);
  useEffect(() => {
    if (boardSource !== "member_equal_weight") return;
    if (!snapshot?.quote_time || snapshot.board_latest == null) return;
    setBars((current) => upsertLiveBar(current, code, snapshot.quote_time!, snapshot.board_latest!, period));
  }, [boardSource, code, period, snapshot]);

  const liveLabel = failed
    ? "实时源暂时不可用"
    : snapshot?.quote_time
      ? `${boardSource === "member_equal_weight" ? "5秒实时" : "成分股5秒实时"} ${shortTime(snapshot.quote_time)} · ${snapshot.quoted_members}/${snapshot.tracked_members}只`
      : "5秒实时连接中";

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
        <TradingChart bars={bars} indicators={["ma", "volume"]} maWindows={[shortMa, longMa]} markers={markers} />
      ) : (
        <div className="sectorEmpty sectorChartEmpty">该板块尚无{periodLabel(period)}缓存，同步后再查看。</div>
      )}
    </>
  );
}

export function SectorLiveMemberRows({ members, shortMa, longMa, period }: { members: MemberRow[]; shortMa: number; longMa: number; period: string }) {
  const { snapshot } = useContext(LiveContext);
  const liveBySymbol = useMemo(() => new Map((snapshot?.members ?? []).map((row) => [row.symbol, row])), [snapshot]);

  return members.map((row) => {
    const live = liveBySymbol.get(row.symbol);
    const latest = live?.latest ?? row.latest;
    const changePct = live?.change_pct ?? row.change_pct;
    return (
      <tr key={row.symbol} className={row.is_leading || row.is_historical_leader ? "leadingMemberRow" : ""}>
        <td><a href={memberDetailHref(row, shortMa, longMa, period)}><strong>{row.name}</strong><small>{row.symbol}</small></a></td>
        <td>{number(latest)}</td>
        <td className={(changePct ?? 0) >= 0 ? "upText" : "downText"}>{signed(changePct)}</td>
        <td><span className={`sectorState ${row.status}`}>{statusLabel(row.status)}</span></td>
        <td>{signed(row.distance_pct)}</td>
        <td>{row.volume_ratio ? row.volume_ratio.toFixed(2) : "--"}</td>
        <td>{row.lead_bars ? `${row.lead_bars}根` : "--"}</td>
        <td className={row.excess_return_pct >= 0 ? "upText" : "downText"}>{row.board_breakout_at ? signed(row.excess_return_pct) : "--"}</td>
        <td>{memberSignal(row)}</td>
      </tr>
    );
  });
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

function statusLabel(status: MemberRow["status"]): string {
  return { breakout: "向上突破", breakdown: "跌破", above: "双线上", near: "临近", below: "双线下", missing: "待缓存" }[status];
}

function memberSignal(row: MemberRow) {
  if (row.signal_now) {
    return <span className="memberCrossSignal"><b className="sectorState breakout">向上突破</b><small>{shortTime(row.last_breakout_at ?? "")} · {number(row.last_breakout_price)}</small></span>;
  }
  if (row.breakdown_now) {
    return <span className="memberCrossSignal"><b className="sectorState breakdown">跌破</b><small>{shortTime(row.last_breakdown_at ?? "")} · {number(row.last_breakdown_price)}</small></span>;
  }
  return <span className={`sectorState ${row.is_leading || row.is_historical_leader ? "prestart" : "missing"}`}>{row.is_leading ? "预启动" : row.is_historical_leader ? "历史向上领先" : row.bars ? "观察" : "待K线"}</span>;
}

function memberDetailHref(row: MemberRow, shortMa: number, longMa: number, period: string): string {
  const params = new URLSearchParams({ symbol: row.symbol, name: row.name, period, ma: `${shortMa},${longMa}` });
  if (row.last_cross_direction && row.last_cross_at && row.last_cross_price != null) {
    params.set("cross_direction", row.last_cross_direction);
    params.set("cross_at", row.last_cross_at);
    params.set("cross_price", String(row.last_cross_price));
  }
  return `/trading?${params.toString()}`;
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
