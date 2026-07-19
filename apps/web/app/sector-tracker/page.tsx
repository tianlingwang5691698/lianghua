import { SectorTrackerControls } from "./SectorTrackerControls";
import { SectorLiveChart, SectorLiveMemberRows, SectorLiveProvider, SectorRealtimeAlerts } from "./SectorLive";

type CrossConfirmation = "trend" | "rebound" | "pullback" | "pending" | "failed";

type MaCrossDetail = {
  window: number;
  last_breakout_at?: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  last_breakout_confirmation?: "trend" | "rebound" | "pending" | "failed" | null;
  last_confirmed_breakout_at?: string | null;
  last_confirmed_breakout_price?: number | null;
  last_confirmed_breakout_confirmation?: "trend" | "rebound" | null;
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_breakdown_confirmation?: "trend" | "pullback" | "pending" | "failed" | null;
  last_confirmed_breakdown_at?: string | null;
  last_confirmed_breakdown_price?: number | null;
  last_confirmed_breakdown_confirmation?: "trend" | "pullback" | null;
  recent_breakouts?: MaCrossEventDetail[];
  recent_breakdowns?: MaCrossEventDetail[];
};

type MaCrossEventDetail = {
  at: string;
  price: number;
  confirmed: boolean;
  confirmation: CrossConfirmation;
};

type SectorRow = {
  code: string;
  name: string;
  kind: string;
  change_pct: number | null;
  status: "breakout" | "breakdown" | "above" | "near" | "below" | "missing";
  ready: boolean;
  bars: number;
  signal_now: boolean;
  breakdown_now: boolean;
  last_breakout_at: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  last_confirmed_breakout_at?: string | null;
  last_confirmed_breakout_price?: number | null;
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_confirmed_breakdown_at?: string | null;
  last_confirmed_breakdown_price?: number | null;
  last_cross_direction?: "breakout" | "breakdown" | null;
  last_cross_at?: string | null;
  last_cross_price?: number | null;
  last_breakout_mas?: number[];
  last_breakdown_mas?: number[];
  ma_crosses?: Record<string, MaCrossDetail>;
  ma_state?: "above_both" | "below_both" | "mixed" | "missing";
  latest_at?: string;
  latest_close?: number;
  short_ma?: number;
  long_ma?: number;
  distance_pct?: number;
  prestart?: boolean;
  leading_count?: number;
};

type ScanResponse = {
  total: number;
  cached: number;
  signals: number;
  breakdowns: number;
  rows: SectorRow[];
};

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

type DetailResponse = {
  code: string;
  name: string;
  kind: string;
  bars: Bar[];
  prestart: boolean;
  leading_count: number;
  historical_leading_count: number;
  leader_lookback_bars: number;
  board_status?: SectorRow["status"];
  board_breakout_at?: string | null;
  board_return_since_breakout_pct?: number;
  board_source?: string;
  scanned_members: number;
  leaders: MemberRow[];
  historical_leaders: MemberRow[];
  members: MemberRow[];
};

type MemberRow = {
  symbol: string;
  code: string;
  name: string;
  latest?: number | null;
  change_pct?: number | null;
  volume?: number | null;
  bars: number;
  status: SectorRow["status"];
  distance_pct?: number | null;
  volume_ratio: number;
  relative_strength_pct: number;
  is_leading: boolean;
  lead_score: number;
  last_breakout_at?: string | null;
  last_breakout_price?: number | null;
  last_breakout_confirmed?: boolean;
  signal_now: boolean;
  breakdown_now: boolean;
  last_breakdown_at?: string | null;
  last_breakdown_price?: number | null;
  last_breakdown_confirmed?: boolean;
  last_cross_direction?: "breakout" | "breakdown" | null;
  last_cross_at?: string | null;
  last_cross_price?: number | null;
  last_breakout_mas?: number[];
  last_breakdown_mas?: number[];
  ma_crosses?: Record<string, MaCrossDetail>;
  ma_state?: "above_both" | "below_both" | "mixed" | "missing";
  is_historical_leader: boolean;
  stock_breakout_at?: string | null;
  stock_breakout_price?: number | null;
  board_breakout_at?: string | null;
  lead_bars: number;
  breakout_volume_ratio: number;
  return_since_board_breakout_pct: number;
  board_return_since_breakout_pct: number;
  excess_return_pct: number;
};

type PageProps = {
  searchParams?: Promise<{
    code?: string;
    kind?: string;
    long_ma?: string;
    period?: string;
    q?: string;
    short_ma?: string;
  }>;
};

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";
const periodLookbackBars: Record<string, number> = { "5m": 480, "15m": 160, "30m": 80, "60m": 40, day: 10 };

async function fetchJson<T>(path: string, fallback: T): Promise<T> {
  try {
    const response = await fetch(`${apiBase}${path}`, { cache: "no-store", signal: AbortSignal.timeout(5000) });
    return response.ok ? ((await response.json()) as T) : fallback;
  } catch {
    return fallback;
  }
}

export default async function SectorTrackerPage({ searchParams }: PageProps) {
  const params = await searchParams;
  const shortMa = numberParam(params?.short_ma, 77);
  const longMa = numberParam(params?.long_ma, 99);
  const period = periodParam(params?.period);
  const periodText = periodLabel(period);
  const leaderLookbackBars = periodLookbackBars[period];
  const kind = "watchlist";
  const query = params?.q?.trim() ?? "";
  const scanPath = `/sector-tracker/scan?short_ma=${shortMa}&long_ma=${longMa}&kind=${encodeURIComponent(kind)}&q=${encodeURIComponent(query)}&limit=500&period=${period}`;
  const scan = await fetchJson<ScanResponse>(scanPath, { total: 0, cached: 0, signals: 0, breakdowns: 0, rows: [] });
  const requestedCode = params?.code?.toUpperCase();
  const selectedCode = scan.rows.some((row) => row.code === requestedCode)
    ? requestedCode ?? ""
    : scan.rows.find((row) => row.ready)?.code ?? scan.rows[0]?.code ?? "";
  const detailRaw = selectedCode
    ? await fetchJson<DetailResponse>(`/sector-tracker/detail/${encodeURIComponent(selectedCode)}?short_ma=${shortMa}&long_ma=${longMa}&period=${period}`, {
        code: selectedCode,
        name: selectedCode,
        kind,
        bars: [],
        prestart: false,
        leading_count: 0,
        historical_leading_count: 0,
        leader_lookback_bars: leaderLookbackBars,
        scanned_members: 0,
        leaders: [],
        historical_leaders: [],
        members: [],
      })
    : { code: "", name: "等待板块缓存", kind, bars: [], prestart: false, leading_count: 0, historical_leading_count: 0, leader_lookback_bars: leaderLookbackBars, scanned_members: 0, leaders: [], historical_leaders: [], members: [] };
  const detail: DetailResponse = {
    ...detailRaw,
    bars: detailRaw.bars ?? [],
    prestart: detailRaw.prestart ?? false,
    leading_count: detailRaw.leading_count ?? 0,
    historical_leading_count: detailRaw.historical_leading_count ?? 0,
    leader_lookback_bars: detailRaw.leader_lookback_bars ?? leaderLookbackBars,
    scanned_members: detailRaw.scanned_members ?? 0,
    leaders: detailRaw.leaders ?? [],
    historical_leaders: detailRaw.historical_leaders ?? [],
    members: detailRaw.members ?? [],
  };
  const selectedRow = scan.rows.find((row) => row.code === selectedCode);
  const prestartCount = scan.rows.filter((row) => row.prestart).length;
  const showHistoricalLeaders = detail.board_status === "breakout" || detail.board_status === "above";
  const showPrestartLeaders = detail.prestart;
  const currentMemberAlerts = detail.members.filter((row) => row.signal_now || row.breakdown_now);
  const showAllMembers = !showHistoricalLeaders && !showPrestartLeaders && currentMemberAlerts.length === 0;
  const displayedLeaders = showHistoricalLeaders
    ? detail.historical_leaders
    : showPrestartLeaders
      ? detail.leaders
      : currentMemberAlerts.length
        ? currentMemberAlerts
        : detail.members;
  const markers = sectorCrossMarkers(selectedRow, shortMa, longMa);

  return (
    <SectorLiveProvider code={selectedCode} longMa={longMa} period={period} shortMa={shortMa}>
    <main className="terminalShell sectorTrackerShell">
      <section className="terminalTopbar sectorTrackerTopbar">
        <div>
          <p className="terminalEyebrow">GUOLIAN WATCHLIST MULTI-PERIOD TRACKER</p>
          <h1>国联自选板块{periodText}追踪</h1>
        </div>
        <div className="modeStack">
          <span className="statusPill safe">MA{shortMa} / MA{longMa}</span>
          <span className="statusPill muted">研究信号</span>
          <a className="statusPill action" href="/trading">返回交易盘</a>
        </div>
      </section>

      <section className="accountStrip sectorTrackerStats">
        <article><span>自选板块总数</span><strong>{scan.total}</strong></article>
        <article><span>已有{periodText}缓存</span><strong>{scan.cached}</strong></article>
        <article><span>双线站上确认</span><strong className={scan.signals > 0 ? "upText" : ""}>{scan.signals}</strong></article>
        <article><span>跌破提醒</span><strong className={scan.breakdowns > 0 ? "downText" : ""}>{scan.breakdowns}</strong></article>
        <article><span>板块预启动</span><strong className={prestartCount > 0 ? "upText" : ""}>{prestartCount}</strong></article>
        <article><span>当前选择</span><strong>{detail.name}</strong></article>
      </section>

      <section className="terminalPanel sectorTrackerToolbar">
        <SectorTrackerControls longMa={longMa} period={period} query={query} shortMa={shortMa} />
      </section>

      <SectorRealtimeAlerts longMa={longMa} period={period} shortMa={shortMa} />

      <section className="sectorTrackerGrid">
        <aside className="terminalPanel sectorTrackerList">
          <div className="panelTitle">
            <h2>国联自选板块</h2>
            <span>双线状态优先排序</span>
          </div>
          {scan.rows.length ? (
            <div className="sectorTableWrap">
              <table>
                <thead><tr><th>板块</th><th>状态</th><th>领先</th><th>距均线</th><th>最近向上/跌破</th></tr></thead>
                <tbody>
                  {scan.rows.map((row) => (
                    <tr key={`${row.kind}-${row.code}`} className={`${row.code === selectedCode ? "selectedSectorRow" : ""} ${row.prestart ? "prestartSectorRow" : ""}`}>
                      <td><a href={sectorOpenHref(row.code, kind, shortMa, longMa, period, query)}><strong>{row.name}</strong><small>{row.code}</small></a></td>
                      <td><span className={`sectorState ${row.prestart ? "prestart" : row.status}`}>{row.prestart ? "预启动" : statusLabel(row.status)}</span></td>
                      <td>{row.leading_count ? `${row.leading_count}只` : "--"}</td>
                      <td>{row.ready ? signed(row.distance_pct) : `${row.bars}/${Math.max(shortMa, longMa) + 1}`}</td>
                      <td>{crossSummary(row)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <div className="sectorEmpty">未读取到国联证券自选板块文件。</div>}
        </aside>

        <section className="terminalPanel sectorTrackerChart">
          <SectorLiveChart
            bars={detail.bars}
            boardSource={detail.board_source}
            code={detail.code}
            longMa={longMa}
            markers={markers}
            name={detail.name}
            period={period}
            shortMa={shortMa}
          />
        </section>

        <aside className="terminalPanel sectorTrackerAlerts">
          <div className="panelTitle">
            <h2>{showHistoricalLeaders ? "历史向上突破领先股" : showPrestartLeaders ? "向上突破领先股" : showAllMembers ? "全部板块个股" : "个股均线提醒"}</h2>
            <span>{detail.scanned_members}/{detail.members.length} 已扫描 · 回溯{detail.leader_lookback_bars}根</span>
          </div>
          <div className="sectorAlertList">
            {displayedLeaders.length ? displayedLeaders.map((row) => (
              <a key={row.symbol} href={stockDetailHref(row, shortMa, longMa, period, showHistoricalLeaders)}>
                <div><strong>{row.name}</strong><span className={`sectorState ${showAllMembers ? row.status : row.breakdown_now ? "breakdown" : "breakout"}`}>{showHistoricalLeaders ? `历史向上领先${row.lead_bars}根` : showAllMembers ? statusLabel(row.status) : row.breakdown_now ? "跌破" : "向上突破"}</span></div>
                <time>{showAllMembers ? `${row.symbol} · 现价 ${price(row.latest)}` : `${row.symbol} · ${eventTime(row, showHistoricalLeaders)} · ${price(eventPrice(row, showHistoricalLeaders))}`}</time>
                <small>{showHistoricalLeaders ? `板块突破后超额 ${signed(row.excess_return_pct)}` : showAllMembers ? `距双均线 ${signed(row.distance_pct)} · 量比 ${row.volume_ratio.toFixed(2)}` : `量比 ${row.volume_ratio.toFixed(2)} · 相对板块 ${signed(row.relative_strength_pct)}`}</small>
              </a>
            )) : <div className="sectorEmpty">{showHistoricalLeaders ? "过去10个交易日内暂无历史向上突破领先股。" : showPrestartLeaders ? "暂无同时满足向上突破、1.5倍量能和相对强度的个股。" : "当前无个股向上突破或跌破提醒。"}</div>}
          </div>
        </aside>
      </section>

      <section className="terminalPanel sectorMembersPanel">
        <div className="panelTitle">
          <h2>{detail.name} 全部成分股</h2>
          <span>国联自选 {detail.members.length} 只 · {periodText}已扫描 {detail.scanned_members} 只</span>
        </div>
        {detail.members.length ? (
          <div className="sectorMembersTable">
            <table>
              <thead><tr><th>个股</th><th>现价</th><th>涨幅</th><th>{periodText}状态</th><th>距双均线</th><th>量比</th><th>领先K</th><th>历史向上突破后超额</th><th>信号</th></tr></thead>
              <tbody>
                <SectorLiveMemberRows members={detail.members} shortMa={shortMa} longMa={longMa} period={period} />
              </tbody>
            </table>
          </div>
        ) : <div className="sectorEmpty">点击左侧自选板块后，读取该组全部个股。</div>}
      </section>
    </main>
    </SectorLiveProvider>
  );
}

function numberParam(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 2 && parsed <= 500 ? parsed : fallback;
}

function periodParam(value: string | undefined): string {
  return ["5m", "15m", "30m", "60m", "day"].includes(value ?? "") ? value! : "15m";
}

function periodLabel(period: string): string {
  return period === "day" ? "日线" : period.replace("m", "分钟");
}

function statusLabel(status: SectorRow["status"]): string {
  return { breakout: "双线上确认", breakdown: "双线下确认", above: "双线上", near: "临近", below: "双线下", missing: "待缓存" }[status];
}

function signed(value: number | null | undefined): string {
  if (value == null) return "--";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

function stockDetailHref(row: MemberRow, shortMa: number, longMa: number, period: string, historical = false): string {
  const direction = historical ? "breakout" : row.last_cross_direction;
  const crossAt = historical ? row.stock_breakout_at : row.last_cross_at;
  const crossPrice = historical ? row.stock_breakout_price : row.last_cross_price;
  const params = new URLSearchParams({
    symbol: row.symbol,
    name: row.name,
    period,
    ma: `${shortMa},${longMa}`,
  });
  if (direction && crossAt && crossPrice != null) {
    params.set("cross_direction", direction);
    params.set("cross_at", crossAt);
    params.set("cross_price", String(crossPrice));
  }
  return `/trading?${params.toString()}`;
}

function eventTime(row: MemberRow, historical: boolean): string {
  const value = historical ? row.stock_breakout_at : row.last_cross_at;
  return exactEventTime(value);
}

function eventPrice(row: MemberRow, historical: boolean): number | null | undefined {
  return historical ? row.stock_breakout_price : row.last_cross_price;
}

function crossSummary(row: SectorRow) {
  return (
    <span className="crossPairSummary">
      <small className="breakout"><b>最近确认突破</b><time>{exactEventTime(row.last_confirmed_breakout_at)}</time><em>{price(row.last_confirmed_breakout_price)}</em></small>
      <small className="breakdown"><b>最近确认跌破</b><time>{exactEventTime(row.last_confirmed_breakdown_at)}</time><em>{price(row.last_confirmed_breakdown_price)}</em></small>
    </span>
  );
}

function exactEventTime(time: string | null | undefined): string {
  return time ? time.slice(0, 16) : "--";
}

function sectorCrossMarkers(row: SectorRow | undefined, shortMa: number, longMa: number) {
  if (!row) return [];
  const markers: { time: string; side: "buy" | "sell"; text: string; detail: string; kind: "ma_cross"; maWindow?: number }[] = [];
  const levelCrosses = Object.values(row.ma_crosses ?? {}).sort((left, right) => left.window - right.window);
  const hasRecentHistory = levelCrosses.some((level) => level.recent_breakouts?.length || level.recent_breakdowns?.length);
  if (hasRecentHistory) {
    for (const level of levelCrosses) {
      for (const event of level.recent_breakouts ?? []) markers.push({
        time: event.at,
        side: "buy",
        kind: "ma_cross",
        maWindow: level.window,
        text: "向上",
        detail: `板块${upConfirmationLabel(event.confirmation)} MA${level.window} · 价格 ${price(event.price)}`,
      });
      for (const event of level.recent_breakdowns ?? []) markers.push({
        time: event.at,
        side: "sell",
        kind: "ma_cross",
        maWindow: level.window,
        text: "向下",
        detail: `板块${downConfirmationLabel(event.confirmation)} MA${level.window} · 价格 ${price(event.price)}`,
      });
    }
    return latestSectorMarkers(markers);
  }
  for (const level of levelCrosses) {
    if (level.last_confirmed_breakout_at) markers.push({
      time: level.last_confirmed_breakout_at,
      side: "buy",
      kind: "ma_cross",
      maWindow: level.window,
      text: `突破${level.window}`,
      detail: `板块${upConfirmationLabel(level.last_confirmed_breakout_confirmation)} MA${level.window} · 价格 ${price(level.last_confirmed_breakout_price)}`,
    });
    if (level.last_confirmed_breakdown_at) markers.push({
      time: level.last_confirmed_breakdown_at,
      side: "sell",
      kind: "ma_cross",
      maWindow: level.window,
      text: `跌破${level.window}`,
      detail: `板块${downConfirmationLabel(level.last_confirmed_breakdown_confirmation)} MA${level.window} · 价格 ${price(level.last_confirmed_breakdown_price)}`,
    });
    if (level.last_breakout_at && level.last_breakout_confirmed === false) markers.push({
      time: level.last_breakout_at,
      side: "buy",
      kind: "ma_cross",
      maWindow: level.window,
      text: `${level.last_breakout_confirmation === "failed" ? "反抽失败" : "上穿"}${level.window}`,
      detail: `板块${upConfirmationLabel(level.last_breakout_confirmation)} MA${level.window} · 价格 ${price(level.last_breakout_price)}`,
    });
    if (level.last_breakdown_at && level.last_breakdown_confirmed === false) markers.push({
      time: level.last_breakdown_at,
      side: "sell",
      kind: "ma_cross",
      maWindow: level.window,
      text: `跌破${level.window}`,
      detail: `板块${downConfirmationLabel(level.last_breakdown_confirmation)} MA${level.window} · 价格 ${price(level.last_breakdown_price)}`,
    });
  }
  if (levelCrosses.length > 0) return latestSectorMarkers(markers);
  if (row.last_breakout_at) {
    markers.push({
      time: row.last_breakout_at,
      side: "buy",
      kind: "ma_cross",
      text: "进入双线上",
      detail: `板块进入 MA${shortMa}/${longMa} 双线上 · 价格 ${price(row.last_breakout_price)}`,
    });
  }
  if (row.last_breakdown_at) {
    markers.push({
      time: row.last_breakdown_at,
      side: "sell",
      kind: "ma_cross",
      text: "进入双线下",
      detail: `板块进入 MA${shortMa}/${longMa} 双线下 · 价格 ${price(row.last_breakdown_price)}`,
    });
  }
  return latestSectorMarkers(markers);
}

function latestSectorMarkers(markers: { time: string; side: "buy" | "sell"; text: string; detail: string; kind: "ma_cross"; maWindow?: number }[]) {
  return (["buy", "sell"] as const).flatMap((side) => {
    const candidates = markers.filter((marker) => marker.side === side);
    if (!candidates.length) return [];
    const times = [...new Set(candidates.map((marker) => marker.time))].sort((left, right) => right.localeCompare(left)).slice(0, 2);
    return times.map((time, index) => {
      const matches = candidates.filter((marker) => marker.time === time);
      return {
        ...matches[0],
        maWindow: matches.length === 1 ? matches[0].maWindow : undefined,
        text: `${side === "buy" ? "向上" : "向下"}${index + 1}`,
        detail: matches.map((marker) => marker.detail).join("；"),
      };
    });
  });
}

function upConfirmationLabel(value: CrossConfirmation | null | undefined): string {
  return value === "rebound" ? "反抽确认·站上" : value === "failed" ? "反抽失败·后续跌破" : value === "pending" ? "向上穿越·反抽未确认" : "向上突破";
}

function downConfirmationLabel(value: CrossConfirmation | null | undefined): string {
  return value === "pullback" ? "跌破确认·站到线下" : value === "failed" ? "回踩失败·后续重回线上" : value === "pending" ? "向下穿越·回踩未确认" : "向下跌破";
}

function price(value: number | null | undefined): string {
  return value == null ? "--" : value.toFixed(2);
}

function sectorHref(code: string, kind: string, shortMa: number, longMa: number, period: string, query: string): string {
  const params = new URLSearchParams({ code, kind, short_ma: String(shortMa), long_ma: String(longMa), period });
  if (query) params.set("q", query);
  return `/sector-tracker?${params.toString()}`;
}

function sectorOpenHref(code: string, kind: string, shortMa: number, longMa: number, period: string, query: string): string {
  const target = sectorHref(code, kind, shortMa, longMa, period, query);
  const params = new URLSearchParams({ code, target });
  return `/api/sector-tracker/open?${params.toString()}`;
}
