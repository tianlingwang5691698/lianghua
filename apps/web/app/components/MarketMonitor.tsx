"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

type DataSymbol = {
  symbol: string;
  name: string;
  source: string;
  userAdded?: boolean;
  leader?: boolean;
  quote?: {
    latest: number | null;
    change_pct: number | null;
    volume: number | null;
    source: string;
    latest_date?: string | null;
  };
};

type MarketMonitorGroup = {
  id: string;
  name: string;
  mode: string;
  code?: string;
  description?: string;
  symbols: DataSymbol[];
};

type MarketMonitorProps = {
  activeSymbol: string;
  focusSymbols: DataSymbol[];
  groups: MarketMonitorGroup[];
  provider: string;
};

const views = ["沪深", "板块", "自选"] as const;
const viewQuery: Record<(typeof views)[number], string> = { 沪深: "hushen", 板块: "sector", 自选: "focus" };
const sortOptions = ["默认", "涨幅", "跌幅", "成交量"] as const;
const sortQuery: Record<(typeof sortOptions)[number], string> = { 默认: "default", 涨幅: "change_desc", 跌幅: "change_asc", 成交量: "volume_desc" };
const focusStorageKey = "quant.focus.symbols.v1";
const layoutStorageKey = "quant.market.layout.v1";
const layoutParamKeys = ["view", "market_sort", "core", "fresh"];
type WarmProgress = {
  current: string;
  done: number;
  failed: number;
  total: number;
};

export function MarketMonitor({ activeSymbol, focusSymbols, groups, provider }: MarketMonitorProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const layoutReadyRef = useRef(false);
  const [focusInput, setFocusInput] = useState(activeSymbol);
  const [customFocusSymbols, setCustomFocusSymbols] = useState<string[]>([]);
  const activeView = viewFromQuery(searchParams.get("view"));
  const activeSort = sortFromQuery(searchParams.get("market_sort"));
  const coreOnly = searchParams.get("core") === "1";
  const freshOnly = searchParams.get("fresh") === "1";
  const symbolInfo = useMemo(() => buildSymbolInfo(groups, focusSymbols), [groups, focusSymbols]);
  const resolvedFocusSymbols = useMemo(() => {
    const defaultRows = focusSymbols.map((row) => enrichSymbol(row, symbolInfo));
    const customRows = customFocusSymbols.map((symbol) => ({
      symbol,
      name: symbolInfo.get(symbol)?.name ?? symbol,
      source: "local",
      quote: symbolInfo.get(symbol)?.quote,
      userAdded: true,
    }));
    return dedupeRows([...defaultRows, ...customRows]);
  }, [customFocusSymbols, focusSymbols, symbolInfo]);
  const allGroups = useMemo(() => {
    const focusGroup: MarketMonitorGroup[] = resolvedFocusSymbols.length > 0
      ? [{ id: "focus", name: "自选股", mode: "focus", code: "FOCUS", description: "研究后重点跟踪标的", symbols: resolvedFocusSymbols }]
      : [];
    return [...focusGroup, ...groups];
  }, [resolvedFocusSymbols, groups]);
  const visibleGroups = allGroups.filter((group) => {
    if (activeView === "沪深") return group.mode === "index";
    if (activeView === "板块") return group.mode === "sector";
    if (activeView === "自选") return group.mode === "focus";
    return false;
  });

  function selectSymbol(symbol: string) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", symbol);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function focusGroup(group: MarketMonitorGroup) {
    const leadSymbol = group.symbols.find((row) => row.leader)?.symbol ?? group.symbols[0]?.symbol;
    if (!leadSymbol) return;
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", leadSymbol);
    params.set("view", viewQuery[activeView]);
    params.set("sector", group.id);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function selectView(view: (typeof views)[number]) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    params.set("view", viewQuery[view]);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function selectSort(sort: (typeof sortOptions)[number]) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    params.set("market_sort", sortQuery[sort]);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  useEffect(() => {
    try {
      const rows = JSON.parse(window.localStorage.getItem(focusStorageKey) ?? "[]");
      if (Array.isArray(rows)) setCustomFocusSymbols(rows.map((row) => normalizeSymbol(String(row))).filter(Boolean));
    } catch {
      setCustomFocusSymbols([]);
    }
  }, []);

  useEffect(() => {
    if (layoutReadyRef.current) return;
    layoutReadyRef.current = true;
    if (layoutParamKeys.some((key) => searchParams.has(key))) return;
    try {
      const layout = JSON.parse(window.localStorage.getItem(layoutStorageKey) ?? "{}");
      const params = new URLSearchParams(searchParams.toString());
      params.set("symbol", activeSymbol);
      if (typeof layout.view === "string") params.set("view", layout.view);
      if (typeof layout.market_sort === "string") params.set("market_sort", layout.market_sort);
      if (layout.core) params.set("core", "1");
      if (layout.fresh) params.set("fresh", "1");
      if (params.toString() !== searchParams.toString()) router.replace(`/trading?${params.toString()}`, { scroll: false });
    } catch {
      // Ignore corrupt local layout state.
    }
  }, [activeSymbol, router, searchParams]);

  useEffect(() => {
    if (!layoutReadyRef.current) return;
    window.localStorage.setItem(layoutStorageKey, JSON.stringify({
      view: viewQuery[activeView],
      market_sort: sortQuery[activeSort],
      core: coreOnly,
      fresh: freshOnly,
    }));
  }, [activeSort, activeView, coreOnly, freshOnly]);

  function addFocusSymbol(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const symbol = normalizeSymbol(focusInput);
    if (!symbol) return;
    const next = [symbol, ...customFocusSymbols.filter((row) => row !== symbol)].slice(0, 30);
    setCustomFocusSymbols(next);
    window.localStorage.setItem(focusStorageKey, JSON.stringify(next));
    selectSymbol(symbol);
  }

  function removeFocusSymbol(symbol: string) {
    const next = customFocusSymbols.filter((row) => row !== symbol);
    setCustomFocusSymbols(next);
    window.localStorage.setItem(focusStorageKey, JSON.stringify(next));
  }

  function toggleCoreOnly() {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    if (coreOnly) params.delete("core");
    else params.set("core", "1");
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function toggleFreshOnly() {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    if (freshOnly) params.delete("fresh");
    else params.set("fresh", "1");
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function resetLayout() {
    window.localStorage.removeItem(layoutStorageKey);
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    for (const key of layoutParamKeys) params.delete(key);
    params.delete("sector");
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  return (
    <div className="marketMonitorGroups">
      <div className="marketViewTabs">
        {views.map((view) => (
          <button key={view} type="button" className={view === activeView ? "active" : ""} onClick={() => selectView(view)}>
            {view}
          </button>
        ))}
      </div>
      <div className="marketSortTabs">
        {sortOptions.map((sort) => (
          <button key={sort} type="button" className={sort === activeSort ? "active" : ""} onClick={() => selectSort(sort)}>
            {sort}
          </button>
        ))}
        <button type="button" className={coreOnly ? "active" : ""} onClick={toggleCoreOnly}>核心</button>
        <button type="button" className={freshOnly ? "active" : ""} onClick={toggleFreshOnly}>只看最新</button>
        <button type="button" className="resetLayoutButton" onClick={resetLayout}>重置</button>
      </div>
      {activeView === "自选" && (
        <form className="focusAddForm" onSubmit={addFocusSymbol}>
          <input value={focusInput} onChange={(event) => setFocusInput(event.target.value)} placeholder="输入代码加入自选" />
          <button type="submit">加入自选</button>
        </form>
      )}
      {visibleGroups.map((group) => (
        <MarketGroup
          key={group.id}
          id={group.id}
          title={group.name}
          mode={group.mode}
          code={group.code}
          description={group.description}
          symbols={group.symbols}
          sort={activeSort}
          coreOnly={coreOnly}
          freshOnly={freshOnly}
          activeSector={searchParams.get("sector")}
          activeSymbol={activeSymbol}
          provider={provider}
          onSelect={selectSymbol}
          onRemove={group.mode === "focus" ? removeFocusSymbol : undefined}
          onFocusGroup={() => focusGroup(group)}
        />
      ))}
      {visibleGroups.length === 0 && <span>暂无{activeView}分组</span>}
    </div>
  );
}

function MarketGroup({
  id,
  title,
  mode,
  code,
  description,
  symbols,
  sort,
  coreOnly,
  freshOnly,
  activeSector,
  activeSymbol,
  provider,
  onSelect,
  onRemove,
  onFocusGroup,
}: {
  id: string;
  title: string;
  mode: string;
  code?: string;
  description?: string;
  symbols: DataSymbol[];
  sort: (typeof sortOptions)[number];
  coreOnly: boolean;
  freshOnly: boolean;
  activeSector: string | null;
  activeSymbol: string;
  provider: string;
  onSelect: (symbol: string) => void;
  onRemove?: (symbol: string) => void;
  onFocusGroup: () => void;
}) {
  const [open, setOpen] = useState(true);
  const [warmConfirm, setWarmConfirm] = useState<"missing" | "all" | null>(null);
  const [warmPending, setWarmPending] = useState(false);
  const [warmProgress, setWarmProgress] = useState<WarmProgress | null>(null);
  const [warmResult, setWarmResult] = useState<string | null>(null);
  const baseRows = coreOnly ? symbols.filter((row) => row.leader) : symbols;
  const freshness = groupFreshness(baseRows);
  const filteredRows = freshOnly && freshness.latestDate ? baseRows.filter((row) => row.quote?.latest_date === freshness.latestDate) : baseRows;
  const rows = sortSymbols(filteredRows, sort);
  const hiddenByFresh = baseRows.length - filteredRows.length;
  const activeCount = rows.filter((row) => row.symbol === activeSymbol).length;
  const isFocused = activeSector === id;
  const summary = groupSummary(rows);
  const freshnessStatus = freshnessClass(freshness);
  const missingRows = rows.filter((row) => !row.quote?.source || row.quote.source === "none");
  const missingCount = missingRows.length;

  async function warmGroupCache(scope: "missing" | "all") {
    if (provider !== "csv" && warmConfirm !== scope) {
      setWarmResult(null);
      setWarmConfirm(scope);
      return;
    }
    const refreshRows = scope === "missing" ? missingRows : rows;
    if (refreshRows.length === 0) return;
    setWarmPending(true);
    setWarmResult(null);
    setWarmProgress({ current: "--", done: 0, failed: 0, total: refreshRows.length });
    let ok = 0;
    let failed = 0;
    for (let index = 0; index < refreshRows.length; index += 1) {
      const row = refreshRows[index];
      setWarmProgress({ current: row.symbol, done: index, failed, total: refreshRows.length });
      try {
        const response = await fetch("/api/data/cache/warm", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ symbol: row.symbol, provider, allow_network: provider !== "csv", limit: 20000 }),
        });
        if (response.ok) ok += 1;
        else failed += 1;
      } catch {
        failed += 1;
      }
      setWarmProgress({ current: row.symbol, done: index + 1, failed, total: refreshRows.length });
    }
    setWarmPending(false);
    setWarmConfirm(null);
    setWarmResult(`${scope === "missing" ? "刷新缺失" : "强制刷新"}完成 ${ok}/${refreshRows.length}${failed ? `，失败 ${failed}` : ""}`);
    setTimeout(() => window.location.reload(), 650);
  }

  return (
    <div className={`marketGroup ${mode} ${isFocused ? "focused" : ""} ${freshnessStatus}`}>
      <div className="marketGroupHeader">
        <button type="button" onClick={() => setOpen((value) => !value)}>
          <strong><b>{open ? "▾" : "▸"} {code ?? modeLabel(mode)}</b>{title}</strong>
          <span>{modeLabel(mode)} / {rows.length}{hiddenByFresh > 0 ? ` / HIDE ${hiddenByFresh}` : ""}{activeCount > 0 ? " / ACTIVE" : ""}{freshnessBadge(freshness)}</span>
        </button>
        <button type="button" className="focusButton" onClick={onFocusGroup}>聚焦</button>
      </div>
      {open && <div className="marketGroupMeta">{description ?? "点击代码直接切换同页 K 线"}</div>}
      {open && (
        <div className="marketGroupActions">
          <button type="button" disabled={warmPending || missingRows.length === 0} onClick={() => warmGroupCache("missing")}>
            {warmPending ? "刷新中..." : provider !== "csv" && warmConfirm === "missing" ? "确认访问外部行情源" : missingCount > 0 ? `只刷新缺失 ${missingCount}` : "已完整缓存"}
          </button>
          <button type="button" className="forceButton" disabled={warmPending || rows.length === 0} onClick={() => warmGroupCache("all")}>
            {provider !== "csv" && warmConfirm === "all" ? "确认强制刷新" : `强制刷新全部 ${rows.length}`}
          </button>
          {warmConfirm ? <button type="button" disabled={warmPending} onClick={() => setWarmConfirm(null)}>取消</button> : null}
          {warmResult ? <span>{warmResult}</span> : null}
        </div>
      )}
      {open && warmProgress ? <WarmProgressBar progress={warmProgress} /> : null}
      {open && (
        <div className="marketGroupSummary">
          <span>涨 <strong className="upText">{summary.up}</strong></span>
          <span>跌 <strong className="downText">{summary.down}</strong></span>
          <span>平 <strong>{summary.flat}</strong></span>
          <span>均幅 <strong className={quoteClass(summary.avgChange)}>{percent(summary.avgChange)}</strong></span>
          <span>总量 <strong>{volume(summary.totalVolume)}</strong></span>
        </div>
      )}
      {open && <div className={`marketFreshness ${freshnessStatus}`}>
        <span>最新 {freshness.latestDate ?? "--"}</span>
        <span>滞后 {freshness.staleCount}</span>
        <span>未知 {freshness.unknownCount}</span>
        <span>过滤 {hiddenByFresh}</span>
      </div>}
      {open && (
        <div className="watchlist">
          {rows.map((row, index) => (
            <div key={row.symbol} className={`marketRankRow ${row.symbol === activeSymbol ? "active" : ""}`}>
              <button type="button" onClick={() => onSelect(row.symbol)}>
                <b className="rankNo">{index + 1}</b>
                <strong>{row.symbol}</strong>
                <em>{row.name}{row.leader ? <i>核心</i> : null}{row.userAdded ? <i>自选</i> : null}</em>
                <span className="quoteLast">{money(row.quote?.latest)}</span>
                <span className={quoteClass(row.quote?.change_pct)}>{percent(row.quote?.change_pct)}</span>
                <small>{volume(row.quote?.volume)}</small>
                <small className="quoteDate">{shortDate(row.quote?.latest_date)}</small>
                <small className={`dataStatusBadge ${quoteStatusClass(row.quote?.source)}`}>{quoteSourceLabel(row.quote?.source)}</small>
              </button>
              {onRemove && row.userAdded ? <button type="button" className="removeFocus" onClick={() => onRemove(row.symbol)}>删</button> : null}
            </div>
          ))}
          {rows.length === 0 && <span>暂无匹配标的</span>}
        </div>
      )}
    </div>
  );
}

function WarmProgressBar({ progress }: { progress: WarmProgress }) {
  const percentDone = progress.total > 0 ? Math.round((progress.done / progress.total) * 100) : 0;
  return (
    <div className="marketWarmProgress">
      <div>
        <span>缓存刷新</span>
        <strong>{progress.done}/{progress.total}</strong>
        <em>{progress.current}</em>
        {progress.failed > 0 ? <b>失败 {progress.failed}</b> : null}
      </div>
      <i><u style={{ width: `${percentDone}%` }} /></i>
    </div>
  );
}

function groupSummary(rows: DataSymbol[]): { up: number; down: number; flat: number; avgChange: number | null; totalVolume: number | null } {
  const changes = rows.map((row) => row.quote?.change_pct).filter((value): value is number => typeof value === "number");
  const totalVolume = rows.reduce((total, row) => total + (row.quote?.volume ?? 0), 0);
  return {
    up: changes.filter((value) => value > 0).length,
    down: changes.filter((value) => value < 0).length,
    flat: changes.filter((value) => value === 0).length,
    avgChange: changes.length > 0 ? changes.reduce((total, value) => total + value, 0) / changes.length : null,
    totalVolume: totalVolume > 0 ? totalVolume : null,
  };
}

function groupFreshness(rows: DataSymbol[]): { latestDate: string | null; staleCount: number; unknownCount: number } {
  const dates = rows.map((row) => row.quote?.latest_date).filter((value): value is string => Boolean(value));
  const latestDate = dates.length > 0 ? dates.reduce((latest, value) => value > latest ? value : latest, dates[0]) : null;
  return {
    latestDate,
    staleCount: latestDate ? dates.filter((value) => value < latestDate).length : 0,
    unknownCount: rows.length - dates.length,
  };
}

function freshnessClass(freshness: { staleCount: number; unknownCount: number }): string {
  if (freshness.unknownCount > 0) return "freshnessUnknown";
  if (freshness.staleCount > 0) return "freshnessStale";
  return "freshnessOk";
}

function freshnessBadge(freshness: { staleCount: number; unknownCount: number }): string {
  if (freshness.unknownCount > 0) return " / UNKNOWN";
  if (freshness.staleCount > 0) return " / STALE";
  return " / FRESH";
}

function sortSymbols(rows: DataSymbol[], sort: (typeof sortOptions)[number]): DataSymbol[] {
  return [...rows].sort((left, right) => {
    if (sort === "默认") {
      if (left.leader !== right.leader) return left.leader ? -1 : 1;
      return sortNumber(right.quote?.change_pct, "desc") - sortNumber(left.quote?.change_pct, "desc");
    }
    if (sort === "成交量") return sortNumber(right.quote?.volume, "desc") - sortNumber(left.quote?.volume, "desc");
    const leftChange = sortNumber(left.quote?.change_pct, sort === "涨幅" ? "desc" : "asc");
    const rightChange = sortNumber(right.quote?.change_pct, sort === "涨幅" ? "desc" : "asc");
    return sort === "涨幅" ? rightChange - leftChange : leftChange - rightChange;
  });
}

function buildSymbolInfo(groups: MarketMonitorGroup[], focusSymbols: DataSymbol[]): Map<string, DataSymbol> {
  const rows = [...groups.flatMap((group) => group.symbols), ...focusSymbols];
  return new Map(rows.map((row) => [row.symbol, row]));
}

function enrichSymbol(row: DataSymbol, info: Map<string, DataSymbol>): DataSymbol {
  const matched = info.get(row.symbol);
  return { ...row, quote: row.quote ?? matched?.quote, name: row.name || matched?.name || row.symbol };
}

function dedupeRows(rows: DataSymbol[]): DataSymbol[] {
  const seen = new Set<string>();
  return rows.filter((row) => {
    if (seen.has(row.symbol)) return false;
    seen.add(row.symbol);
    return true;
  });
}

function normalizeSymbol(value: string): string {
  const text = value.trim().toUpperCase();
  if (!text) return "";
  if (text.includes(".")) return text;
  if (/^[69]/.test(text)) return `${text}.SH`;
  return `${text}.SZ`;
}

function sortNumber(value: number | null | undefined, direction: "asc" | "desc"): number {
  if (value === null || value === undefined) return direction === "asc" ? Number.POSITIVE_INFINITY : Number.NEGATIVE_INFINITY;
  return value;
}

function modeLabel(value: string): string {
  if (value === "index") return "INDEX";
  if (value === "focus") return "FOCUS";
  return "SECTOR";
}

function viewFromQuery(value: string | null): (typeof views)[number] {
  if (value === "sector") return "板块";
  if (value === "focus") return "自选";
  return "沪深";
}

function sortFromQuery(value: string | null): (typeof sortOptions)[number] {
  if (value === "change_desc") return "涨幅";
  if (value === "change_asc") return "跌幅";
  if (value === "volume_desc") return "成交量";
  return "默认";
}

function money(value: number | null | undefined): string {
  if (value === null || value === undefined) return "--";
  return value.toFixed(2);
}

function percent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "--";
  const sign = value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function volume(value: number | null | undefined): string {
  if (value === null || value === undefined) return "--";
  if (value >= 100000000) return `${(value / 100000000).toFixed(1)}亿`;
  if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
  return `${value}`;
}

function shortDate(value: string | null | undefined): string {
  if (!value) return "--";
  return value.length >= 10 ? value.slice(5, 10) : value;
}

function quoteClass(value: number | null | undefined): string {
  if ((value ?? 0) > 0) return "upText";
  if ((value ?? 0) < 0) return "downText";
  return "mutedText";
}

function quoteSourceLabel(source: string | null | undefined): string {
  if (source === "cache") return "CACHE";
  if (source === "csv") return "CSV";
  if (!source || source === "none") return "NO DATA";
  return source.toUpperCase();
}

function quoteStatusClass(source: string | null | undefined): string {
  if (source === "cache") return "statusCache";
  if (source === "csv") return "statusCsv";
  return "statusMissing";
}
