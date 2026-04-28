"use client";

import { useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

type DataSymbol = {
  symbol: string;
  name: string;
  source: string;
};

type MarketMonitorGroup = {
  id: string;
  name: string;
  mode: string;
  symbols: DataSymbol[];
};

type MarketMonitorProps = {
  activeSymbol: string;
  focusSymbols: DataSymbol[];
  groups: MarketMonitorGroup[];
};

const views = ["全部", "指数", "板块", "自选"] as const;

export function MarketMonitor({ activeSymbol, focusSymbols, groups }: MarketMonitorProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [activeView, setActiveView] = useState<(typeof views)[number]>("全部");
  const allGroups = useMemo(() => {
    const focusGroup: MarketMonitorGroup[] = focusSymbols.length > 0
      ? [{ id: "focus", name: "自选股", mode: "focus", symbols: focusSymbols }]
      : [];
    return [...focusGroup, ...groups];
  }, [focusSymbols, groups]);
  const visibleGroups = allGroups.filter((group) => {
    if (activeView === "指数") return group.mode === "index";
    if (activeView === "板块") return group.mode === "sector";
    if (activeView === "自选") return group.mode === "focus";
    return true;
  });

  function selectSymbol(symbol: string) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", symbol);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  return (
    <div className="marketMonitorGroups">
      <div className="marketViewTabs">
        {views.map((view) => (
          <button key={view} type="button" className={view === activeView ? "active" : ""} onClick={() => setActiveView(view)}>
            {view}
          </button>
        ))}
      </div>
      {visibleGroups.map((group) => (
        <MarketGroup
          key={group.id}
          title={group.name}
          mode={group.mode}
          symbols={group.symbols}
          activeSymbol={activeSymbol}
          onSelect={selectSymbol}
        />
      ))}
      {visibleGroups.length === 0 && <span>暂无市场监控分组</span>}
    </div>
  );
}

function MarketGroup({
  title,
  mode,
  symbols,
  activeSymbol,
  onSelect,
}: {
  title: string;
  mode: string;
  symbols: DataSymbol[];
  activeSymbol: string;
  onSelect: (symbol: string) => void;
}) {
  const [open, setOpen] = useState(true);
  const activeCount = symbols.filter((row) => row.symbol === activeSymbol).length;

  return (
    <div className={`marketGroup ${mode}`}>
      <button type="button" className="marketGroupHeader" onClick={() => setOpen((value) => !value)}>
        <strong>{open ? "▾" : "▸"} {title}</strong>
        <span>{modeLabel(mode)} / {symbols.length}{activeCount > 0 ? " / ACTIVE" : ""}</span>
      </button>
      {open && (
        <div className="watchlist">
          {symbols.map((row) => (
            <button key={row.symbol} type="button" className={row.symbol === activeSymbol ? "active" : ""} onClick={() => onSelect(row.symbol)}>
              <strong>{row.symbol}</strong><em>{row.name}</em><small>{row.source}</small>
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
