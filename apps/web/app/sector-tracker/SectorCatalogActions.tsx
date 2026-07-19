"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { syncBarLimit } from "./syncBudget";

type SearchRow = {
  added: boolean;
  change_pct: number | null;
  code: string;
  kind: string;
  name: string;
};

export function SectorSearchResults({ longMa, period, rows, shortMa }: { longMa: number; period: string; rows: SearchRow[]; shortMa: number }) {
  const router = useRouter();
  const [pending, setPending] = useState("");
  const [message, setMessage] = useState("");

  async function addSector(row: SearchRow) {
    setPending(row.code);
    setMessage("");
    try {
      const response = await fetch("/api/sector-tracker/custom", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          allow_network: true,
          code: row.code,
          period,
          bar_limit: syncBarLimit(period, longMa),
          max_member_bars: 60,
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "加入失败");
      const params = new URLSearchParams({
        code: row.code,
        period,
        short_ma: String(shortMa),
        long_ma: String(longMa),
      });
      router.push(`/sector-tracker?${params.toString()}`);
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "加入失败");
    } finally {
      setPending("");
    }
  }

  return (
    <section className="sectorSearchResults" aria-label="板块搜索结果">
      {rows.map((row) => (
        <div key={`${row.kind}-${row.code}`}>
          <span><strong>{row.name}</strong><small>{row.code} · {row.kind === "concept" ? "概念" : "行业"}</small></span>
          <button type="button" onClick={() => void addSector(row)} disabled={row.added || pending === row.code}>
            {row.added ? "已加入" : pending === row.code ? "加入中" : "加入"}
          </button>
        </div>
      ))}
      {message ? <p>{message}</p> : null}
    </section>
  );
}

export function RemoveCustomSectorButton({ code, fallbackHref, name }: { code: string; fallbackHref: string; name: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);

  async function removeSector() {
    setPending(true);
    try {
      const response = await fetch(`/api/sector-tracker/custom/${encodeURIComponent(code)}`, { method: "DELETE" });
      if (!response.ok) return;
      router.replace(fallbackHref);
      router.refresh();
    } finally {
      setPending(false);
    }
  }

  return (
    <button className="sectorRemoveButton" type="button" onClick={() => void removeSector()} disabled={pending} title={`移除${name}`} aria-label={`移除${name}`}>
      ×
    </button>
  );
}
