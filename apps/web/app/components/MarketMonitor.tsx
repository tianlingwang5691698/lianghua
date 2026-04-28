"use client";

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

export function MarketMonitor({ activeSymbol, focusSymbols, groups }: MarketMonitorProps) {
  const router = useRouter();
  const searchParams = useSearchParams();

  function selectSymbol(symbol: string) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", symbol);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  return (
    <div className="marketMonitorGroups">
      {focusSymbols.length > 0 && (
        <MarketGroup title="重点自选" mode="focus" symbols={focusSymbols} activeSymbol={activeSymbol} onSelect={selectSymbol} />
      )}
      {groups.map((group) => (
        <MarketGroup
          key={group.id}
          title={group.name}
          mode={group.mode}
          symbols={group.symbols}
          activeSymbol={activeSymbol}
          onSelect={selectSymbol}
        />
      ))}
      {groups.length === 0 && <span>暂无市场监控分组</span>}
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
  return (
    <div className="marketGroup">
      <div className="marketGroupHeader"><strong>{title}</strong><span>{modeLabel(mode)}</span></div>
      <div className="watchlist">
        {symbols.map((row) => (
          <button key={row.symbol} type="button" className={row.symbol === activeSymbol ? "active" : ""} onClick={() => onSelect(row.symbol)}>
            <strong>{row.symbol}</strong><em>{row.name}</em><small>{row.source}</small>
          </button>
        ))}
      </div>
    </div>
  );
}

function modeLabel(value: string): string {
  if (value === "index") return "INDEX";
  if (value === "focus") return "FOCUS";
  return "SECTOR";
}
