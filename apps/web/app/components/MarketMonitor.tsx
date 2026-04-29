"use client";

import { useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

type DataSymbol = {
  symbol: string;
  name: string;
  source: string;
  leader?: boolean;
  quote?: {
    latest: number | null;
    change_pct: number | null;
    volume: number | null;
    source: string;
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
};

const views = ["沪深", "板块", "自选"] as const;
const viewQuery: Record<(typeof views)[number], string> = { 沪深: "hushen", 板块: "sector", 自选: "focus" };
const sortOptions = ["默认", "涨幅", "跌幅", "成交量"] as const;
const sortQuery: Record<(typeof sortOptions)[number], string> = { 默认: "default", 涨幅: "change_desc", 跌幅: "change_asc", 成交量: "volume_desc" };

export function MarketMonitor({ activeSymbol, focusSymbols, groups }: MarketMonitorProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeView = viewFromQuery(searchParams.get("view"));
  const activeSort = sortFromQuery(searchParams.get("market_sort"));
  const coreOnly = searchParams.get("core") === "1";
  const allGroups = useMemo(() => {
    const focusGroup: MarketMonitorGroup[] = focusSymbols.length > 0
      ? [{ id: "focus", name: "自选股", mode: "focus", code: "FOCUS", description: "研究后重点跟踪标的", symbols: focusSymbols }]
      : [];
    return [...focusGroup, ...groups];
  }, [focusSymbols, groups]);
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

  function toggleCoreOnly() {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    if (coreOnly) params.delete("core");
    else params.set("core", "1");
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
      </div>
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
          activeSector={searchParams.get("sector")}
          activeSymbol={activeSymbol}
          onSelect={selectSymbol}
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
  activeSector,
  activeSymbol,
  onSelect,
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
  activeSector: string | null;
  activeSymbol: string;
  onSelect: (symbol: string) => void;
  onFocusGroup: () => void;
}) {
  const [open, setOpen] = useState(true);
  const rows = sortSymbols(coreOnly ? symbols.filter((row) => row.leader) : symbols, sort);
  const activeCount = rows.filter((row) => row.symbol === activeSymbol).length;
  const isFocused = activeSector === id;
  const summary = groupSummary(rows);

  return (
    <div className={`marketGroup ${mode} ${isFocused ? "focused" : ""}`}>
      <div className="marketGroupHeader">
        <button type="button" onClick={() => setOpen((value) => !value)}>
          <strong><b>{open ? "▾" : "▸"} {code ?? modeLabel(mode)}</b>{title}</strong>
          <span>{modeLabel(mode)} / {rows.length}{activeCount > 0 ? " / ACTIVE" : ""}</span>
        </button>
        <button type="button" className="focusButton" onClick={onFocusGroup}>聚焦</button>
      </div>
      {open && <div className="marketGroupMeta">{description ?? "点击代码直接切换同页 K 线"}</div>}
      {open && (
        <div className="marketGroupSummary">
          <span>涨 <strong className="upText">{summary.up}</strong></span>
          <span>跌 <strong className="downText">{summary.down}</strong></span>
          <span>平 <strong>{summary.flat}</strong></span>
          <span>均幅 <strong className={quoteClass(summary.avgChange)}>{percent(summary.avgChange)}</strong></span>
          <span>总量 <strong>{volume(summary.totalVolume)}</strong></span>
        </div>
      )}
      {open && (
        <div className="watchlist">
          {rows.map((row) => (
            <button key={row.symbol} type="button" className={row.symbol === activeSymbol ? "active" : ""} onClick={() => onSelect(row.symbol)}>
              <strong>{row.symbol}</strong>
              <em>{row.name}{row.leader ? <i>核心</i> : null}</em>
              <span className="quoteLast">{money(row.quote?.latest)}</span>
              <span className={quoteClass(row.quote?.change_pct)}>{percent(row.quote?.change_pct)}</span>
              <small>{volume(row.quote?.volume)}</small>
              <small className={`dataStatusBadge ${quoteStatusClass(row.quote?.source)}`}>{quoteSourceLabel(row.quote?.source)}</small>
            </button>
          ))}
          {rows.length === 0 && <span>暂无匹配标的</span>}
        </div>
      )}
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

function sortSymbols(rows: DataSymbol[], sort: (typeof sortOptions)[number]): DataSymbol[] {
  if (sort === "默认") return rows;
  return [...rows].sort((left, right) => {
    if (sort === "成交量") return nullableNumber(right.quote?.volume) - nullableNumber(left.quote?.volume);
    const leftChange = nullableNumber(left.quote?.change_pct);
    const rightChange = nullableNumber(right.quote?.change_pct);
    return sort === "涨幅" ? rightChange - leftChange : leftChange - rightChange;
  });
}

function nullableNumber(value: number | null | undefined): number {
  return value ?? Number.NEGATIVE_INFINITY;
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
