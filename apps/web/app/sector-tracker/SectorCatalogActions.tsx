"use client";

import { useRouter } from "next/navigation";
import { MouseEvent as ReactMouseEvent, PointerEvent as ReactPointerEvent, ReactNode, useRef, useState } from "react";
import { syncBarLimit } from "./syncBudget";

type SearchRow = {
  added: boolean;
  change_pct: number | null;
  code: string;
  kind: string;
  name: string;
};

export function BoardRowsDragScroll({ children }: { children: ReactNode }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const dragRef = useRef({ pointerId: -1, startX: 0, startY: 0, startScrollLeft: 0, active: false });
  const suppressClickRef = useRef(false);
  const [dragging, setDragging] = useState(false);

  function handlePointerDown(event: ReactPointerEvent<HTMLDivElement>) {
    const container = containerRef.current;
    if (!container || event.button !== 0 || container.scrollWidth <= container.clientWidth) return;
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      startScrollLeft: container.scrollLeft,
      active: false,
    };
    container.setPointerCapture(event.pointerId);
  }

  function handlePointerMove(event: ReactPointerEvent<HTMLDivElement>) {
    const container = containerRef.current;
    const drag = dragRef.current;
    if (!container || drag.pointerId !== event.pointerId) return;
    const deltaX = event.clientX - drag.startX;
    const deltaY = event.clientY - drag.startY;
    if (!drag.active) {
      if (Math.abs(deltaX) < 6 || Math.abs(deltaX) <= Math.abs(deltaY)) return;
      drag.active = true;
      suppressClickRef.current = true;
      setDragging(true);
    }
    event.preventDefault();
    container.scrollLeft = drag.startScrollLeft - deltaX;
  }

  function finishPointer(event: ReactPointerEvent<HTMLDivElement>) {
    const container = containerRef.current;
    if (dragRef.current.pointerId !== event.pointerId) return;
    if (container?.hasPointerCapture(event.pointerId)) container.releasePointerCapture(event.pointerId);
    dragRef.current.pointerId = -1;
    setDragging(false);
    if (suppressClickRef.current) window.setTimeout(() => { suppressClickRef.current = false; }, 0);
  }

  function suppressDraggedClick(event: ReactMouseEvent<HTMLDivElement>) {
    if (!suppressClickRef.current) return;
    event.preventDefault();
    event.stopPropagation();
    suppressClickRef.current = false;
  }

  return (
    <div
      ref={containerRef}
      className={`sectorBoardRows ${dragging ? "dragging" : ""}`}
      onClickCapture={suppressDraggedClick}
      onPointerCancel={finishPointer}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={finishPointer}
    >
      {children}
    </div>
  );
}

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
          max_member_bars: 200,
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
