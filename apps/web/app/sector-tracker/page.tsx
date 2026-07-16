import { TradingChart } from "../components/TradingChart";
import { SectorTrackerControls } from "./SectorTrackerControls";

type SectorRow = {
  code: string;
  name: string;
  kind: string;
  change_pct: number | null;
  status: "breakout" | "above" | "near" | "below" | "missing";
  ready: boolean;
  bars: number;
  signal_now: boolean;
  last_breakout_at: string | null;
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
  scanned_members: number;
  leaders: MemberRow[];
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
};

type PageProps = {
  searchParams?: Promise<{
    code?: string;
    kind?: string;
    long_ma?: string;
    q?: string;
    short_ma?: string;
  }>;
};

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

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
  const kind = ["all", "industry", "concept"].includes(params?.kind ?? "") ? String(params?.kind) : "industry";
  const query = params?.q?.trim() ?? "";
  const scanPath = `/sector-tracker/scan?short_ma=${shortMa}&long_ma=${longMa}&kind=${encodeURIComponent(kind)}&q=${encodeURIComponent(query)}&limit=500`;
  const scan = await fetchJson<ScanResponse>(scanPath, { total: 0, cached: 0, signals: 0, rows: [] });
  const selectedCode = params?.code ?? scan.rows.find((row) => row.ready)?.code ?? scan.rows[0]?.code ?? "";
  const detailRaw = selectedCode
    ? await fetchJson<DetailResponse>(`/sector-tracker/detail/${encodeURIComponent(selectedCode)}?short_ma=${shortMa}&long_ma=${longMa}`, {
        code: selectedCode,
        name: selectedCode,
        kind,
        bars: [],
        prestart: false,
        leading_count: 0,
        scanned_members: 0,
        leaders: [],
        members: [],
      })
    : { code: "", name: "等待板块缓存", kind, bars: [], prestart: false, leading_count: 0, scanned_members: 0, leaders: [], members: [] };
  const detail: DetailResponse = {
    ...detailRaw,
    bars: detailRaw.bars ?? [],
    prestart: detailRaw.prestart ?? false,
    leading_count: detailRaw.leading_count ?? 0,
    scanned_members: detailRaw.scanned_members ?? 0,
    leaders: detailRaw.leaders ?? [],
    members: detailRaw.members ?? [],
  };
  const selectedRow = scan.rows.find((row) => row.code === selectedCode);
  const prestartCount = scan.rows.filter((row) => row.prestart).length;
  const markers = selectedRow?.last_breakout_at
    ? [{ time: selectedRow.last_breakout_at, side: "buy" as const, text: `突破 MA${shortMa}/${longMa}` }]
    : [];

  return (
    <main className="terminalShell sectorTrackerShell">
      <section className="terminalTopbar sectorTrackerTopbar">
        <div>
          <p className="terminalEyebrow">A-SHARE SECTOR 5M TRACKER</p>
          <h1>板块5分钟突破追踪</h1>
        </div>
        <div className="modeStack">
          <span className="statusPill safe">MA{shortMa} / MA{longMa}</span>
          <span className="statusPill muted">研究信号</span>
          <a className="statusPill action" href="/trading">返回交易盘</a>
        </div>
      </section>

      <section className="accountStrip sectorTrackerStats">
        <article><span>板块总数</span><strong>{scan.total}</strong></article>
        <article><span>已有5分钟缓存</span><strong>{scan.cached}</strong></article>
        <article><span>板块预启动</span><strong className={prestartCount > 0 ? "upText" : ""}>{prestartCount}</strong></article>
        <article><span>当前选择</span><strong>{detail.name}</strong></article>
      </section>

      <section className="terminalPanel sectorTrackerToolbar">
        <SectorTrackerControls kind={kind} longMa={longMa} query={query} shortMa={shortMa} />
      </section>

      <section className="sectorTrackerGrid">
        <aside className="terminalPanel sectorTrackerList">
          <div className="panelTitle">
            <h2>板块扫描</h2>
            <span>突破优先排序</span>
          </div>
          {scan.rows.length ? (
            <div className="sectorTableWrap">
              <table>
                <thead><tr><th>板块</th><th>状态</th><th>领先</th><th>距均线</th><th>涨幅</th></tr></thead>
                <tbody>
                  {scan.rows.map((row) => (
                    <tr key={`${row.kind}-${row.code}`} className={`${row.code === selectedCode ? "selectedSectorRow" : ""} ${row.prestart ? "prestartSectorRow" : ""}`}>
                      <td><a href={sectorOpenHref(row.code, kind, shortMa, longMa, query)}><strong>{row.name}</strong><small>{row.code}</small></a></td>
                      <td><span className={`sectorState ${row.prestart ? "prestart" : row.status}`}>{row.prestart ? "预启动" : statusLabel(row.status)}</span></td>
                      <td>{row.leading_count ? `${row.leading_count}只` : "--"}</td>
                      <td>{row.ready ? signed(row.distance_pct) : `${row.bars}/${Math.max(shortMa, longMa) + 1}`}</td>
                      <td className={(row.change_pct ?? 0) >= 0 ? "upText" : "downText"}>{signed(row.change_pct)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <div className="sectorEmpty">点击“刷新行情”建立全部行业与概念板块目录。</div>}
        </aside>

        <section className="terminalPanel sectorTrackerChart">
          <div className="panelTitle">
            <h2>{detail.name} 5分钟K线</h2>
            <span>{detail.code || "NO DATA"} · {detail.bars.length} BARS</span>
          </div>
          {detail.bars.length ? (
            <TradingChart bars={detail.bars} indicators={["ma", "volume"]} maWindows={[shortMa, longMa]} markers={markers} />
          ) : (
            <div className="sectorEmpty sectorChartEmpty">该板块尚无原生5分钟缓存，刷新后再查看。</div>
          )}
        </section>

        <aside className="terminalPanel sectorTrackerAlerts">
          <div className="panelTitle">
            <h2>领先异动股</h2>
            <span>{detail.scanned_members}/{detail.members.length} 已扫描</span>
          </div>
          <div className="sectorAlertList">
            {detail.leaders.length ? detail.leaders.map((row) => (
              <a key={row.symbol} href={`/trading?symbol=${encodeURIComponent(row.symbol)}&period=5m&ma=${shortMa},${longMa}`}>
                <div><strong>{row.name}</strong><span className="sectorState prestart">领先</span></div>
                <time>{row.symbol} · {row.last_breakout_at ?? "--"}</time>
                <small>量比 {row.volume_ratio.toFixed(2)} · 相对板块 {signed(row.relative_strength_pct)}</small>
              </a>
            )) : <div className="sectorEmpty">暂无同时满足双均线突破、1.5倍量能和相对强度的个股。</div>}
          </div>
        </aside>
      </section>

      <section className="terminalPanel sectorMembersPanel">
        <div className="panelTitle">
          <h2>{detail.name} 全部成分股</h2>
          <span>国联板块 {detail.members.length} 只 · 5分钟已扫描 {detail.scanned_members} 只</span>
        </div>
        {detail.members.length ? (
          <div className="sectorMembersTable">
            <table>
              <thead><tr><th>个股</th><th>现价</th><th>涨幅</th><th>5分钟状态</th><th>距双均线</th><th>量比</th><th>相对板块</th><th>信号</th></tr></thead>
              <tbody>
                {detail.members.map((row) => (
                  <tr key={row.symbol} className={row.is_leading ? "leadingMemberRow" : ""}>
                    <td><a href={`/trading?symbol=${encodeURIComponent(row.symbol)}&period=5m&ma=${shortMa},${longMa}`}><strong>{row.name}</strong><small>{row.symbol}</small></a></td>
                    <td>{number(row.latest)}</td>
                    <td className={(row.change_pct ?? 0) >= 0 ? "upText" : "downText"}>{signed(row.change_pct)}</td>
                    <td><span className={`sectorState ${row.status}`}>{statusLabel(row.status)}</span></td>
                    <td>{signed(row.distance_pct)}</td>
                    <td>{row.volume_ratio ? row.volume_ratio.toFixed(2) : "--"}</td>
                    <td className={row.relative_strength_pct >= 0 ? "upText" : "downText"}>{signed(row.relative_strength_pct)}</td>
                    <td><span className={`sectorState ${row.is_leading ? "prestart" : "missing"}`}>{row.is_leading ? "领先异动" : row.bars ? "观察" : "待K线"}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <div className="sectorEmpty">点击左侧板块后，将从国联本地板块文件读取全部成分股。</div>}
      </section>
    </main>
  );
}

function numberParam(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 2 && parsed <= 500 ? parsed : fallback;
}

function statusLabel(status: SectorRow["status"]): string {
  return { breakout: "刚突破", above: "双线上", near: "临近", below: "双线下", missing: "待缓存" }[status];
}

function signed(value: number | null | undefined): string {
  if (value == null) return "--";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

function number(value: number | null | undefined): string {
  return value == null ? "--" : value.toFixed(2);
}

function sectorHref(code: string, kind: string, shortMa: number, longMa: number, query: string): string {
  const params = new URLSearchParams({ code, kind, short_ma: String(shortMa), long_ma: String(longMa) });
  if (query) params.set("q", query);
  return `/sector-tracker?${params.toString()}`;
}

function sectorOpenHref(code: string, kind: string, shortMa: number, longMa: number, query: string): string {
  const target = sectorHref(code, kind, shortMa, longMa, query);
  const params = new URLSearchParams({ code, target });
  return `/api/sector-tracker/open?${params.toString()}`;
}
