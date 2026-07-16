from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path

from packages.sector_tracker.eastmoney import EastmoneySectorProvider
from packages.sector_tracker.scanner import scan_sector


class SectorTrackerStore:
    def __init__(self, root: Path, provider: EastmoneySectorProvider) -> None:
        self.root = root
        self.provider = provider
        self.root.mkdir(parents=True, exist_ok=True)

    def read_catalog(self) -> list[dict[str, object]]:
        path = self.root / "catalog.json"
        if not path.exists():
            return []
        return list(json.loads(path.read_text(encoding="utf-8")).get("sectors") or [])

    def refresh_catalog(self) -> list[dict[str, object]]:
        sectors = self.provider.get_catalog("all")
        self._write_json(
            self.root / "catalog.json",
            {"updated_at": datetime.now().isoformat(timespec="seconds"), "sectors": sectors},
        )
        return sectors

    def read_bars(self, code: str, period: str = "5m") -> list[dict[str, object]]:
        path = self.root / f"{code.upper()}_{period}.json"
        return list(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else []

    def refresh_bars(self, code: str, period: str = "5m", limit: int = 180) -> list[dict[str, object]]:
        rows = self.provider.get_bars(code, period=period, limit=limit)
        self._write_json(self.root / f"{code.upper()}_{period}.json", rows)
        return rows

    def refresh_many(
        self,
        sectors: list[dict[str, object]],
        period: str = "5m",
        limit: int = 180,
        workers: int = 4,
    ) -> dict[str, object]:
        completed: list[str] = []
        failed: list[dict[str, str]] = []
        with ThreadPoolExecutor(max_workers=max(1, min(workers, 8))) as executor:
            futures = {
                executor.submit(self.refresh_bars, str(row["code"]), period, limit): str(row["code"])
                for row in sectors
            }
            for future in as_completed(futures):
                code = futures[future]
                try:
                    future.result()
                    completed.append(code)
                except Exception as exc:
                    failed.append({"code": code, "error": str(exc)[:160]})
        return {"completed": completed, "failed": failed}

    def scan(
        self,
        short_ma: int,
        long_ma: int,
        kind: str = "all",
        query: str = "",
    ) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        query_lower = query.strip().lower()
        for sector in self.read_catalog():
            if kind in {"industry", "concept"} and sector.get("kind") != kind:
                continue
            if query_lower and query_lower not in str(sector.get("name", "")).lower() and query_lower not in str(sector.get("code", "")).lower():
                continue
            bars = self.read_bars(str(sector["code"]))
            rows.append({**sector, **scan_sector(bars, short_ma=short_ma, long_ma=long_ma)})
        priority = {"breakout": 0, "above": 1, "near": 2, "below": 3, "missing": 4}
        return sorted(
            rows,
            key=lambda row: (
                priority.get(str(row.get("status")), 9),
                -float(row.get("change_pct") or -999),
                str(row.get("name")),
            ),
        )

    @staticmethod
    def _write_json(path: Path, value: object) -> None:
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
