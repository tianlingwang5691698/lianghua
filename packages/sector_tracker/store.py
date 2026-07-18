from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path

from packages.sector_tracker.eastmoney import EastmoneySectorProvider
from packages.sector_tracker.guolian_blocks import GuolianBlockProvider
from packages.sector_tracker.scanner import historical_leader_lookback_bars, scan_leading_members, scan_sector
from packages.data.tencent_quote_provider import TencentQuoteProvider
from packages.data.hybrid_provider import MinuteProvider


class SectorTrackerStore:
    def __init__(
        self,
        root: Path,
        provider: EastmoneySectorProvider,
        guolian_provider: GuolianBlockProvider,
        stock_provider: TencentQuoteProvider,
        fallback_minute_provider: MinuteProvider | None = None,
    ) -> None:
        self.root = root
        self.provider = provider
        self.guolian_provider = guolian_provider
        self.stock_provider = stock_provider
        self.fallback_minute_provider = fallback_minute_provider
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "members").mkdir(parents=True, exist_ok=True)

    def read_catalog(self) -> list[dict[str, object]]:
        return self._watchlist_catalog()

    def refresh_catalog(self) -> list[dict[str, object]]:
        sectors = self._watchlist_catalog()
        self._write_json(
            self.root / "catalog.json",
            {"updated_at": datetime.now().isoformat(timespec="seconds"), "sectors": sectors},
        )
        return sectors

    def _watchlist_catalog(self) -> list[dict[str, object]]:
        reader = getattr(self.guolian_provider, "get_watchlist_blocks", None)
        if reader is None:
            return []
        return [{key: value for key, value in row.items() if key != "members"} for row in reader()]

    def read_bars(self, code: str, period: str = "15m") -> list[dict[str, object]]:
        path = self.root / f"{code.upper()}_{period}.json"
        return list(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else []

    def refresh_bars(self, code: str, period: str = "15m", limit: int = 180) -> list[dict[str, object]]:
        rows = self.provider.get_bars(code, period=period, limit=limit)
        self._write_json(self.root / f"{code.upper()}_{period}.json", rows)
        self._write_json(self.root / f"{code.upper()}_{period}_meta.json", {"board_source": "eastmoney"})
        return rows

    def read_members(self, code: str) -> list[dict[str, object]]:
        path = self.root / f"{code.upper()}_members.json"
        return list(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else []

    def read_member_bars(self, symbol: str, period: str = "15m") -> list[dict[str, object]]:
        path = self.root / "members" / f"{symbol.replace('.', '_')}_{period}.json"
        return list(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else []

    def live_snapshot(self, sector: dict[str, object], period: str = "15m") -> dict[str, object]:
        members = self.read_members(str(sector["code"]))
        tracked = [row for row in members if str(row.get("symbol") or "").endswith((".SH", ".SZ"))]
        symbols = [str(row["symbol"]) for row in tracked]
        quotes: dict[str, dict[str, object]] = {}
        error: str | None = None
        try:
            for index in range(0, len(symbols), 80):
                quotes.update(self.stock_provider.get_quotes(symbols[index : index + 80]))
        except Exception as exc:
            error = str(exc)[:160]

        normalized_prices: list[float] = []
        live_members: list[dict[str, object]] = []
        quote_times: list[str] = []
        for member in tracked:
            symbol = str(member["symbol"])
            bars = self.read_member_bars(symbol, period)
            quote = quotes.get(symbol) or {}
            latest = quote.get("latest")
            if latest is None and bars:
                latest = bars[-1].get("close")
            if latest is not None and bars and float(bars[0].get("close") or 0):
                normalized_prices.append(float(latest) / float(bars[0]["close"]) * 100)
            quote_time = str(quote.get("latest_time") or "")
            if quote_time:
                quote_times.append(quote_time)
            live_members.append(
                {
                    "symbol": symbol,
                    "latest": latest,
                    "change_pct": _quote_pct(quote.get("change_pct")),
                    "volume": quote.get("volume"),
                    "quote_time": quote_time or None,
                }
            )

        return {
            "code": sector["code"],
            "name": sector["name"],
            "source": "tencent" if quotes else "cache",
            "quote_time": max(quote_times) if quote_times else None,
            "board_latest": round(sum(normalized_prices) / len(normalized_prices), 4) if normalized_prices else None,
            "quoted_members": len(quotes),
            "tracked_members": len(tracked),
            "members": live_members,
            "error": error,
        }

    def refresh_sector_members(
        self,
        sector: dict[str, object],
        period: str = "15m",
        limit: int = 180,
        max_member_bars: int = 30,
    ) -> dict[str, object]:
        code = str(sector["code"])
        board_bars = self.read_bars(code, period)
        board_failed: str | None = None
        is_watchlist = sector.get("kind") == "watchlist"
        if is_watchlist:
            board_bars = []
        else:
            try:
                board_bars = self.refresh_bars(code, period=period, limit=limit)
            except Exception as exc:
                board_failed = str(exc)[:160]
        members = self.guolian_provider.get_constituents(str(sector["name"]), str(sector.get("kind") or "all"))
        quote_symbols = [str(row["symbol"]) for row in members if str(row["symbol"]).endswith((".SH", ".SZ"))]
        quotes: dict[str, dict[str, object]] = {}
        for index in range(0, len(quote_symbols), 80):
            quotes.update(self.stock_provider.get_quotes(quote_symbols[index : index + 80]))
        enriched = [
            {
                **row,
                "name": (quotes.get(str(row["symbol"])) or {}).get("name") or row["name"],
                "latest": (quotes.get(str(row["symbol"])) or {}).get("latest"),
                "change_pct": _quote_pct((quotes.get(str(row["symbol"])) or {}).get("change_pct")),
                "volume": (quotes.get(str(row["symbol"])) or {}).get("volume"),
            }
            for row in members
        ]
        self._write_json(self.root / f"{code.upper()}_members.json", enriched)
        ranked = sorted(enriched, key=lambda row: float(row.get("change_pct") or -999), reverse=True)
        selected = [row for row in ranked if str(row["symbol"]).endswith((".SH", ".SZ"))][:max_member_bars]
        result = self._refresh_member_bars(selected, period=period, limit=limit)
        board_source = "eastmoney" if not is_watchlist and board_failed is None and len(board_bars) >= limit else "cache"
        if is_watchlist or len(board_bars) < limit:
            synthetic = _equal_weight_board_bars(
                code,
                str(sector["name"]),
                {str(row["symbol"]): self.read_member_bars(str(row["symbol"]), period) for row in selected},
                limit,
            )
            if is_watchlist or len(synthetic) > len(board_bars):
                board_bars = synthetic
                board_source = "member_equal_weight"
                self._write_json(self.root / f"{code.upper()}_{period}.json", board_bars)
                self._write_json(
                    self.root / f"{code.upper()}_{period}_meta.json",
                    {"board_source": board_source, "native_error": board_failed},
                )
        return {
            "board_bars": len(board_bars),
            "board_source": board_source,
            "board_failed": board_failed,
            "members": len(enriched),
            "selected": len(selected),
            **result,
        }

    def _refresh_member_bars(
        self,
        members: list[dict[str, object]],
        period: str,
        limit: int,
    ) -> dict[str, object]:
        completed: list[str] = []
        failed: list[dict[str, str]] = []
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(
                    self._get_member_bars,
                    str(row["symbol"]),
                    period,
                    limit,
                ): str(row["symbol"])
                for row in members
            }
            for future in as_completed(futures):
                symbol = futures[future]
                try:
                    bars = future.result()
                    self._write_json(self.root / "members" / f"{symbol.replace('.', '_')}_{period}.json", bars)
                    completed.append(symbol)
                except Exception as exc:
                    failed.append({"symbol": symbol, "error": str(exc)[:160]})
        return {"completed": completed, "failed": failed}

    def _get_member_bars(self, symbol: str, period: str, limit: int) -> list[dict[str, object]]:
        if period == "day":
            return [
                {
                    "symbol": row.symbol,
                    "trade_date": row.trade_date.isoformat(),
                    "open": row.open,
                    "high": row.high,
                    "low": row.low,
                    "close": row.close,
                    "volume": row.volume,
                    "amount": row.amount,
                }
                for row in self.stock_provider.get_bars(symbol)[-limit:]
            ]
        rows = self.stock_provider.get_minute_bars(symbol, period.removesuffix("m"), limit)
        if len(rows) >= limit or self.fallback_minute_provider is None:
            return rows
        fallback = self.fallback_minute_provider.get_minute_bars(symbol, period.removesuffix("m"), limit)
        return fallback if len(fallback) > len(rows) else rows

    def refresh_many(
        self,
        sectors: list[dict[str, object]],
        period: str = "15m",
        limit: int = 180,
        workers: int = 4,
    ) -> dict[str, object]:
        completed: list[str] = []
        failed: list[dict[str, str]] = []
        with ThreadPoolExecutor(max_workers=max(1, min(workers, 8))) as executor:
            futures = {
                executor.submit(
                    self.refresh_sector_members if row.get("kind") == "watchlist" else self.refresh_bars,
                    row if row.get("kind") == "watchlist" else str(row["code"]),
                    period,
                    limit,
                ): str(row["code"])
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
        period: str = "15m",
    ) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        query_lower = query.strip().lower()
        for sector in self.read_catalog():
            if kind in {"industry", "concept"} and sector.get("kind") != kind:
                continue
            if query_lower and query_lower not in str(sector.get("name", "")).lower() and query_lower not in str(sector.get("code", "")).lower():
                continue
            bars = self.read_bars(str(sector["code"]), period)
            board_scan = scan_sector(bars, short_ma=short_ma, long_ma=long_ma)
            members = self.read_members(str(sector["code"]))
            member_bars = {str(row["symbol"]): self.read_member_bars(str(row["symbol"]), period) for row in members}
            lead_scan = scan_leading_members(
                bars,
                members,
                member_bars,
                short_ma=short_ma,
                long_ma=long_ma,
                leader_lookback_bars=historical_leader_lookback_bars(period),
            )
            display_leading_count = lead_scan["leading_count"] if lead_scan["prestart"] else (
                lead_scan["historical_leading_count"]
                if board_scan.get("status") in {"breakout", "above"}
                else 0
            )
            rows.append(
                {
                    **sector,
                    **board_scan,
                    "prestart": lead_scan["prestart"],
                    "leading_count": display_leading_count,
                    "historical_leading_count": lead_scan["historical_leading_count"],
                }
            )
        priority = {"prestart": -1, "breakout": 0, "breakdown": 1, "above": 2, "near": 3, "below": 4, "missing": 5}
        return sorted(
            rows,
            key=lambda row: (
                priority.get("prestart" if row.get("prestart") else str(row.get("status")), 9),
                -float(row.get("change_pct") or -999),
                str(row.get("name")),
            ),
        )

    def detail(self, sector: dict[str, object], short_ma: int, long_ma: int, period: str = "15m") -> dict[str, object]:
        code = str(sector["code"])
        bars = self.read_bars(code, period)
        members = self.read_members(code)
        member_bars = {str(row["symbol"]): self.read_member_bars(str(row["symbol"]), period) for row in members}
        lead_scan = scan_leading_members(
            bars,
            members,
            member_bars,
            short_ma=short_ma,
            long_ma=long_ma,
            leader_lookback_bars=historical_leader_lookback_bars(period),
        )
        meta_path = self.root / f"{code.upper()}_{period}_meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        return {**sector, **meta, "period": period, "bars": bars, **lead_scan}

    @staticmethod
    def _write_json(path: Path, value: object) -> None:
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _quote_pct(value: object) -> float | None:
    return round(float(value) * 100, 3) if value is not None else None


def _equal_weight_board_bars(
    code: str,
    name: str,
    member_bars: dict[str, list[dict[str, object]]],
    limit: int,
) -> list[dict[str, object]]:
    series = {symbol: rows[-limit:] for symbol, rows in member_bars.items() if rows}
    if not series:
        return []
    bases = {symbol: float(rows[0]["close"]) for symbol, rows in series.items() if float(rows[0]["close"])}
    by_time: dict[str, list[tuple[dict[str, object], float]]] = {}
    for symbol, rows in series.items():
        base = bases.get(symbol)
        if not base:
            continue
        for row in rows:
            by_time.setdefault(str(row["trade_date"]), []).append((row, base))
    minimum_members = max(1, (len(series) + 1) // 2)
    output: list[dict[str, object]] = []
    for trade_date in sorted(by_time):
        values = by_time[trade_date]
        if len(values) < minimum_members:
            continue
        output.append(
            {
                "symbol": code,
                "name": name,
                "trade_date": trade_date,
                "open": round(sum(float(row["open"]) / base for row, base in values) * 100 / len(values), 4),
                "high": round(sum(float(row["high"]) / base for row, base in values) * 100 / len(values), 4),
                "low": round(sum(float(row["low"]) / base for row, base in values) * 100 / len(values), 4),
                "close": round(sum(float(row["close"]) / base for row, base in values) * 100 / len(values), 4),
                "volume": sum(int(float(row.get("volume") or 0)) for row, _ in values),
                "amount": sum(float(row.get("amount") or 0) for row, _ in values),
            }
        )
    return output[-limit:]
