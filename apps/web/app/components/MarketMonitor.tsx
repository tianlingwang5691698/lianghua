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

export function MarketMonitor({ activeSymbol, focusSymbols, groups }: MarketMonitorProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeView = viewFromQuery(searchParams.get("view"));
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

  function selectView(view: (typeof views)[number]) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", activeSymbol);
    params.set("view", viewQuery[view]);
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
      {visibleGroups.map((group) => (
        <MarketGroup
          key={group.id}
          title={group.name}
          mode={group.mode}
          code={group.code}
          description={group.description}
          symbols={group.symbols}
          activeSymbol={activeSymbol}
          onSelect={selectSymbol}
        />
      ))}
      {visibleGroups.length === 0 && <span>暂无{activeView}分组</span>}
    </div>
  );
}

function MarketGroup({
  title,
  mode,
  code,
  description,
  symbols,
  activeSymbol,
  onSelect,
}: {
  title: string;
  mode: string;
  code?: string;
  description?: string;
  symbols: DataSymbol[];
  activeSymbol: string;
  onSelect: (symbol: string) => void;
}) {
  const [open, setOpen] = useState(true);
  const activeCount = symbols.filter((row) => row.symbol === activeSymbol).length;

  return (
    <div className={`marketGroup ${mode}`}>
      <button type="button" className="marketGroupHeader" onClick={() => setOpen((value) => !value)}>
        <strong><b>{open ? "▾" : "▸"} {code ?? modeLabel(mode)}</b>{title}</strong>
        <span>{modeLabel(mode)} / {symbols.length}{activeCount > 0 ? " / ACTIVE" : ""}</span>
      </button>
      {open && <div className="marketGroupMeta">{description ?? "点击代码直接切换同页 K 线"}</div>}
      {open && (
        <div className="watchlist">
          {symbols.map((row) => (
            <button key={row.symbol} type="button" className={row.symbol === activeSymbol ? "active" : ""} onClick={() => onSelect(row.symbol)}>
              <strong>{row.symbol}</strong>
              <em>{row.name}{row.leader ? <i>核心</i> : null}</em>
              <span className="quoteLast">{money(row.quote?.latest)}</span>
              <span className={quoteClass(row.quote?.change_pct)}>{percent(row.quote?.change_pct)}</span>
              <small>{volume(row.quote?.volume)}</small>
            </button>
          ))}
        </div>
      )}
    </div>
  );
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
