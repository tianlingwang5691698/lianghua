from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import os
from pathlib import Path
import time
from typing import Callable
from uuid import uuid4

from packages.sector_tracker.eastmoney import EastmoneySectorProvider
from packages.sector_tracker.guolian_blocks import GuolianBlockProvider
from packages.sector_tracker.scanner import (
    BOARD_DIRECTION_BREADTH_PCT,
    NEAR_MA_THRESHOLD_PCT,
    adaptive_board_near_threshold_pct,
    atr_percent,
    historical_leader_lookback_bars,
    scan_five_minute_entry_setups,
    scan_leading_members,
    scan_sector,
)
from packages.data.tencent_quote_provider import TencentQuoteProvider
from packages.data.hybrid_provider import MinuteProvider


TRACKED_MARKET_SUFFIXES = (".SH", ".SZ", ".BJ")
ProgressCallback = Callable[[dict[str, object]], None]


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
        rows = self._watchlist_catalog()
        known_codes = {str(row.get("code")) for row in rows}
        rows.extend(row for row in self._custom_catalog() if str(row.get("code")) not in known_codes)
        return rows

    def refresh_catalog(self) -> list[dict[str, object]]:
        sectors = self.read_catalog()
        self._write_json(
            self.root / "catalog.json",
            {"updated_at": datetime.now().isoformat(timespec="seconds"), "sectors": sectors},
        )
        return sectors

    def search_remote_catalog(self, query: str, limit: int = 20) -> list[dict[str, object]]:
        added_codes = {str(row.get("code")) for row in self._custom_catalog()}
        query_lower = query.strip().lower()
        catalog = self._read_remote_catalog_cache() or self._remote_catalog()
        rows = [
            row
            for row in catalog
            if query_lower in str(row.get("name") or "").lower()
            or query_lower in str(row.get("code") or "").lower()
        ]
        rows.sort(
            key=lambda row: (
                str(row.get("name") or "").lower() != query_lower,
                len(str(row.get("name") or "")),
                str(row.get("name") or ""),
            )
        )
        return [
            {**row, "added": str(row.get("code")) in added_codes}
            for row in rows[: max(1, min(limit, 50))]
        ]

    def add_custom_sector(
        self,
        code: str,
        period: str = "15m",
        limit: int = 600,
        max_member_bars: int = 200,
    ) -> dict[str, object]:
        normalized_code = code.strip().upper()
        sector = next((row for row in self._remote_catalog() if str(row.get("code")) == normalized_code), None)
        if sector is None:
            raise ValueError("sector not found")
        custom_sector = {
            **sector,
            "source": "eastmoney_custom",
            "editable": True,
        }
        custom_rows = [row for row in self._custom_catalog() if str(row.get("code")) != normalized_code]
        custom_rows.append(custom_sector)
        self._write_custom_catalog(custom_rows)
        result = self.refresh_sector_members(
            custom_sector,
            period=period,
            limit=limit,
            max_member_bars=max_member_bars,
        )
        return {"sector": custom_sector, **result}

    def remove_custom_sector(self, code: str) -> bool:
        normalized_code = code.strip().upper()
        rows = self._custom_catalog()
        remaining = [row for row in rows if str(row.get("code")) != normalized_code]
        if len(remaining) == len(rows):
            return False
        self._write_custom_catalog(remaining)
        return True

    def _watchlist_catalog(self) -> list[dict[str, object]]:
        reader = getattr(self.guolian_provider, "get_watchlist_blocks", None)
        if reader is None:
            return []
        return [{key: value for key, value in row.items() if key != "members"} for row in reader()]

    def _custom_catalog(self) -> list[dict[str, object]]:
        path = self.root / "custom_catalog.json"
        if not path.exists():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return list(payload.get("sectors") or []) if isinstance(payload, dict) else []

    def _write_custom_catalog(self, sectors: list[dict[str, object]]) -> None:
        self._write_json(
            self.root / "custom_catalog.json",
            {"updated_at": datetime.now().isoformat(timespec="seconds"), "sectors": sectors},
        )

    def _remote_catalog(self) -> list[dict[str, object]]:
        path = self.root / "eastmoney_catalog.json"
        cached_rows = self._read_remote_catalog_cache()
        if path.exists():
            if cached_rows and time.time() - path.stat().st_mtime < 3600:
                return cached_rows
        try:
            rows = self.provider.get_catalog()
        except Exception:
            if cached_rows:
                return cached_rows
            raise
        if not rows and cached_rows:
            return cached_rows
        self._write_json(
            path,
            {"updated_at": datetime.now().isoformat(timespec="seconds"), "sectors": rows},
        )
        return rows

    def _read_remote_catalog_cache(self) -> list[dict[str, object]]:
        path = self.root / "eastmoney_catalog.json"
        if not path.exists():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return list(payload.get("sectors") or []) if isinstance(payload, dict) else []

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

    def live_snapshot(
        self,
        sector: dict[str, object],
        period: str = "15m",
        short_ma: int = 77,
        long_ma: int = 99,
        quote_map: dict[str, dict[str, object]] | None = None,
    ) -> dict[str, object]:
        code = str(sector["code"])
        members = self.read_members(code)
        symbols = sorted(
            {
                str(member["symbol"])
                for member in members
                if str(member.get("symbol") or "").endswith(TRACKED_MARKET_SUFFIXES)
            }
        )
        quotes = {
            symbol: dict(quote)
            for symbol in symbols
            if (quote := (quote_map or {}).get(symbol)) is not None
        }
        error: str | None = None
        if quote_map is None:
            try:
                for index in range(0, len(symbols), 80):
                    quotes.update(self.stock_provider.get_quotes(symbols[index : index + 80]))
            except Exception as exc:
                error = str(exc)[:160]
        selected = self._live_sector_snapshot(sector, members, quotes, period, short_ma, long_ma)
        return {
            **selected,
            "source": "tencent" if quotes else "cache",
            "error": error,
            "alerts": list(selected.get("alerts") or []),
            "tracked_groups": 1,
            "universe_tracked_members": len(symbols),
            "universe_quoted_members": len(quotes),
            "near_threshold_pct": NEAR_MA_THRESHOLD_PCT,
            "board_near_threshold_pct": selected.get("board_near_threshold_pct"),
            "boards": {code: selected},
        }

    def live_multi_period_snapshot(
        self,
        sector: dict[str, object],
        periods: list[str],
        short_ma: int = 77,
        long_ma: int = 99,
        quote_map: dict[str, dict[str, object]] | None = None,
    ) -> dict[str, object]:
        sectors = self.read_catalog()
        if not any(str(row.get("code")) == str(sector["code"]) for row in sectors):
            sectors.append(sector)
        members_by_code = {str(row["code"]): self.read_members(str(row["code"])) for row in sectors}
        symbols = sorted(
            {
                str(member["symbol"])
                for members in members_by_code.values()
                for member in members
                if str(member.get("symbol") or "").endswith(TRACKED_MARKET_SUFFIXES)
            }
        )
        quotes: dict[str, dict[str, object]] = dict(quote_map or {})
        error: str | None = None
        if quote_map is None:
            try:
                for index in range(0, len(symbols), 80):
                    quotes.update(self.stock_provider.get_quotes(symbols[index : index + 80]))
            except Exception as exc:
                error = str(exc)[:160]
        period_snapshots: dict[str, dict[str, object]] = {}
        for period in dict.fromkeys(periods):
            snapshots = [
                self._live_sector_snapshot(
                    row,
                    members_by_code.get(str(row["code"]), []),
                    quotes,
                    period,
                    short_ma,
                    long_ma,
                )
                for row in sectors
            ]
            selected = next(
                (row for row in snapshots if str(row.get("code")) == str(sector["code"])),
                self._live_sector_snapshot(sector, [], quotes, period, short_ma, long_ma),
            )
            alerts = [alert for row in snapshots for alert in list(row.get("alerts") or [])]
            alerts.sort(
                key=lambda row: (
                    row.get("alert_type") == "cross",
                    bool(row.get("trend_confirmed")),
                    bool(row.get("board_context_ok")),
                    str(row.get("time") or ""),
                ),
                reverse=True,
            )
            period_snapshots[period] = {
                **selected,
                "source": "tencent" if quotes else "cache",
                "error": error,
                "alerts": alerts,
                "tracked_groups": len(snapshots),
                "universe_tracked_members": len(symbols),
                "universe_quoted_members": len(quotes),
                "near_threshold_pct": NEAR_MA_THRESHOLD_PCT,
                "board_near_threshold_pct": selected.get("board_near_threshold_pct"),
                "boards": {str(row["code"]): row for row in snapshots},
            }
        quote_times = [str(row.get("quote_time") or "") for row in period_snapshots.values()]
        return {
            "source": "tencent" if quotes else "cache",
            "error": error,
            "quote_time": max(quote_times) if quote_times else None,
            "periods": period_snapshots,
        }

    def _live_sector_snapshot(
        self,
        sector: dict[str, object],
        members: list[dict[str, object]],
        quotes: dict[str, dict[str, object]],
        period: str,
        short_ma: int,
        long_ma: int,
    ) -> dict[str, object]:
        tracked = [row for row in members if str(row.get("symbol") or "").endswith(TRACKED_MARKET_SUFFIXES)]
        normalized_prices: list[float] = []
        live_members: list[dict[str, object]] = []
        completed_member_bars: dict[str, list[dict[str, object]]] = {}
        quote_times: list[str] = []
        trend_counts = {"up": 0, "down": 0, "mixed": 0}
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
            live_bars = _upsert_live_quote(bars, symbol, quote, period)
            completed_count = _completed_bar_count(live_bars, quote, period)
            completed_member_bars[symbol] = live_bars[:completed_count]
            completed_times = [str(item["trade_date"]) for item in live_bars[:completed_count][-8:]]
            member_scan = scan_sector(
                live_bars,
                short_ma=short_ma,
                long_ma=long_ma,
                completed_bars=completed_count,
            )
            completed_member_scan = (
                scan_sector(live_bars[:completed_count], short_ma=short_ma, long_ma=long_ma)
                if period in {"5m", "15m", "30m", "60m"}
                else {}
            )
            five_minute_entry_setups = (
                scan_five_minute_entry_setups(
                    live_bars[:completed_count],
                    short_ma=short_ma,
                    long_ma=long_ma,
                )
                if period == "5m"
                else {}
            )
            trend = str(member_scan.get("trend_direction") or "mixed")
            trend_counts[trend if trend in trend_counts else "mixed"] += 1
            live_members.append(
                {
                    "symbol": symbol,
                    "name": member.get("name") or symbol,
                    "latest": latest,
                    "change_pct": _quote_pct(quote.get("change_pct")),
                    "volume": quote.get("volume"),
                    "quote_time": quote_time or None,
                    "latest_at": member_scan.get("latest_at"),
                    "status": member_scan.get("status"),
                    "signal_now": member_scan.get("signal_now", False),
                    "breakdown_now": member_scan.get("breakdown_now", False),
                    "last_breakout_at": member_scan.get("last_breakout_at"),
                    "last_breakout_price": member_scan.get("last_breakout_price"),
                    "last_breakout_confirmed": member_scan.get("last_breakout_confirmed", False),
                    "last_confirmed_breakout_at": member_scan.get("last_confirmed_breakout_at"),
                    "last_confirmed_breakout_price": member_scan.get("last_confirmed_breakout_price"),
                    "last_breakout_mas": member_scan.get("last_breakout_mas", []),
                    "last_breakdown_at": member_scan.get("last_breakdown_at"),
                    "last_breakdown_price": member_scan.get("last_breakdown_price"),
                    "last_breakdown_confirmed": member_scan.get("last_breakdown_confirmed", False),
                    "last_confirmed_breakdown_at": member_scan.get("last_confirmed_breakdown_at"),
                    "last_confirmed_breakdown_price": member_scan.get("last_confirmed_breakdown_price"),
                    "last_breakdown_mas": member_scan.get("last_breakdown_mas", []),
                    "last_cross_at": member_scan.get("last_cross_at"),
                    "last_cross_price": member_scan.get("last_cross_price"),
                    "ma_crosses": member_scan.get("ma_crosses", {}),
                    "ma_state": member_scan.get("ma_state", "missing"),
                    "trend_direction": trend,
                    "completed_times": completed_times,
                    "completed_ma_state": completed_member_scan.get("ma_state", "missing"),
                    "completed_breakdown_now": completed_member_scan.get("breakdown_now", False),
                    "completed_latest_at": completed_member_scan.get("latest_at"),
                    "completed_latest_close": completed_member_scan.get("latest_close"),
                    "completed_short_ma": completed_member_scan.get("short_ma"),
                    "completed_long_ma": completed_member_scan.get("long_ma"),
                    "five_minute_entry_setups": five_minute_entry_setups,
                }
            )
        quote_time = max(quote_times) if quote_times else None
        board_latest = round(sum(normalized_prices) / len(normalized_prices), 4) if normalized_prices else None
        board_bars = self.read_bars(str(sector["code"]), period)
        board_quote = {"latest": board_latest, "latest_time": quote_time} if board_latest is not None else {}
        live_board_bars = _upsert_live_quote(board_bars, str(sector["code"]), board_quote, period)
        board_scan = scan_sector(
            live_board_bars,
            short_ma=short_ma,
            long_ma=long_ma,
            completed_bars=len(live_board_bars) - 1 if board_quote.get("latest") is not None else len(live_board_bars),
        )
        completed_board_bars = live_board_bars[:-1] if board_quote.get("latest") is not None else live_board_bars
        completed_board_scan = (
            scan_sector(completed_board_bars, short_ma=short_ma, long_ma=long_ma)
            if period in {"5m", "15m", "30m", "60m"}
            else {}
        )
        if period == "15m":
            leader_rows = scan_leading_members(
                completed_board_bars,
                tracked,
                completed_member_bars,
                short_ma=short_ma,
                long_ma=long_ma,
                leader_lookback_bars=historical_leader_lookback_bars(period),
            ).get("members") or []
            leaders_by_symbol = {str(row.get("symbol") or ""): row for row in leader_rows}
            for row in live_members:
                leader = leaders_by_symbol.get(str(row.get("symbol") or ""), {})
                row.update(
                    {
                        "leader_breakout_at": leader.get("stock_breakout_at"),
                        "leader_lead_bars": leader.get("lead_bars"),
                        "leader_excess_return_pct": leader.get("excess_return_pct"),
                        "leader_breakout_volume_ratio": leader.get("breakout_volume_ratio"),
                    }
                )
        completed_board_times = [str(item["trade_date"]) for item in completed_board_bars[-16:]]
        scanned = sum(trend_counts.values())
        up_breadth = trend_counts["up"] / scanned * 100 if scanned else 0.0
        down_breadth = trend_counts["down"] / scanned * 100 if scanned else 0.0
        board_trend = _consistent_board_trend(live_board_bars, board_scan)
        board_ma_crosses = board_scan.get("ma_crosses") or {}
        board_atr_pct = atr_percent(completed_board_bars)
        board_near_threshold_pct = adaptive_board_near_threshold_pct(completed_board_bars)
        alerts: list[dict[str, object]] = []

        def add_alert(
            row: dict[str, object],
            level: dict[str, object],
            direction: str,
            alert_type: str,
            entity_type: str,
            event_time: str,
            event_price: object,
            trend_confirmed: bool = True,
            confirmation_kind: object = None,
        ) -> None:
            ma_window = int(level.get("window") or 0)
            board_level = board_ma_crosses.get(str(ma_window)) or {}
            board_distance = float(board_level.get("distance_pct") or 0)
            board_near = abs(board_distance) <= board_near_threshold_pct
            breadth = up_breadth if direction == "breakout" else down_breadth
            context_ok = (
                board_trend == ("up" if direction == "breakout" else "down")
                and board_near
                and breadth >= BOARD_DIRECTION_BREADTH_PCT
            )
            alerts.append(
                {
                    "id": f"{sector['code']}|{row['symbol']}|{period}|{entity_type}|{alert_type}|{direction}|MA{ma_window}|{event_time}",
                    "alert_type": alert_type,
                    "entity_type": entity_type,
                    "board_code": sector["code"],
                    "board_name": sector["name"],
                    "symbol": row["symbol"],
                    "name": row["name"],
                    "period": period,
                    "direction": direction,
                    "ma_window": ma_window,
                    "ma_value": level.get("current_ma"),
                    "distance_pct": level.get("distance_pct"),
                    "trend_confirmed": trend_confirmed,
                    "confirmation_kind": confirmation_kind,
                    "time": event_time or None,
                    "price": event_price,
                    "board_context_ok": context_ok,
                    "board_trend": board_trend,
                    "board_near_ma": board_near,
                    "breadth_pct": round(breadth, 1),
                    "board_distance_pct": round(board_distance, 2),
                    "board_atr14_pct": round(board_atr_pct, 3),
                    "board_near_threshold_pct": board_near_threshold_pct,
                    "change_pct": row.get("change_pct"),
                }
            )

        for row in live_members:
            for level in (row.get("ma_crosses") or {}).values():
                crossed = False
                for direction, flag, time_key, price_key, confirmed_key in (
                    ("breakout", "breakout_now", "last_breakout_at", "last_breakout_price", "last_breakout_confirmed"),
                    ("breakdown", "breakdown_now", "last_breakdown_at", "last_breakdown_price", "last_breakdown_confirmed"),
                ):
                    if not level.get(flag):
                        continue
                    crossed = True
                    cross_at = str(level.get(time_key) or quote_time or "")
                    confirmation_key = "last_breakout_confirmation" if direction == "breakout" else "last_breakdown_confirmation"
                    add_alert(row, level, direction, "cross", "stock", cross_at, level.get(price_key) or row.get("latest"), bool(level.get(confirmed_key)), level.get(confirmation_key))
                for direction, flag, confirmation_key in (
                    ("breakout", "breakout_confirmation_now", "last_breakout_confirmation"),
                    ("breakdown", "breakdown_confirmation_now", "last_breakdown_confirmation"),
                ):
                    if level.get(flag):
                        crossed = True
                        confirmed_at_key = "last_breakout_confirmation_at" if direction == "breakout" else "last_breakdown_confirmation_at"
                        confirmed_price_key = "last_breakout_confirmation_price" if direction == "breakout" else "last_breakdown_confirmation_price"
                        confirmed_at = str(level.get(confirmed_at_key) or row.get("latest_at") or quote_time or "")
                        add_alert(row, level, direction, "confirm", "stock", confirmed_at, level.get(confirmed_price_key) or row.get("latest"), True, level.get(confirmation_key))
                if not crossed and level.get("approaching_now") and level.get("approach_direction"):
                    near_at = str(row.get("latest_at") or quote_time or "")
                    add_alert(row, level, str(level["approach_direction"]), "near", "stock", near_at, row.get("latest"))

        board_row = {"symbol": sector["code"], "name": sector["name"]}
        for level in board_ma_crosses.values():
            crossed = False
            for direction, flag, time_key, price_key, confirmed_key in (
                ("breakout", "breakout_now", "last_breakout_at", "last_breakout_price", "last_breakout_confirmed"),
                ("breakdown", "breakdown_now", "last_breakdown_at", "last_breakdown_price", "last_breakdown_confirmed"),
            ):
                if not level.get(flag):
                    continue
                crossed = True
                cross_at = str(level.get(time_key) or quote_time or "")
                confirmation_key = "last_breakout_confirmation" if direction == "breakout" else "last_breakdown_confirmation"
                add_alert(board_row, level, direction, "cross", "board", cross_at, level.get(price_key) or board_latest, bool(level.get(confirmed_key)), level.get(confirmation_key))
            for direction, flag, confirmation_key in (
                ("breakout", "breakout_confirmation_now", "last_breakout_confirmation"),
                ("breakdown", "breakdown_confirmation_now", "last_breakdown_confirmation"),
            ):
                if level.get(flag):
                    crossed = True
                    confirmed_at_key = "last_breakout_confirmation_at" if direction == "breakout" else "last_breakdown_confirmation_at"
                    confirmed_price_key = "last_breakout_confirmation_price" if direction == "breakout" else "last_breakdown_confirmation_price"
                    confirmed_at = str(level.get(confirmed_at_key) or board_scan.get("latest_at") or quote_time or "")
                    add_alert(board_row, level, direction, "confirm", "board", confirmed_at, level.get(confirmed_price_key) or board_latest, True, level.get(confirmation_key))
            if not crossed and level.get("approaching_now") and level.get("approach_direction"):
                near_at = str(board_scan.get("latest_at") or quote_time or "")
                add_alert(board_row, level, str(level["approach_direction"]), "near", "board", near_at, board_latest)
        return {
            "code": sector["code"],
            "name": sector["name"],
            "quote_time": quote_time,
            "board_latest": board_latest,
            "board": board_scan,
            "board_completed_times": completed_board_times,
            "board_completed_ma_state": completed_board_scan.get("ma_state", "missing"),
            "board_bars": live_board_bars,
            "breadth": {
                "up_pct": round(up_breadth, 1),
                "down_pct": round(down_breadth, 1),
                "up_count": trend_counts["up"],
                "down_count": trend_counts["down"],
                "total": scanned,
            },
            "board_atr14_pct": round(board_atr_pct, 3),
            "board_near_threshold_pct": board_near_threshold_pct,
            "quoted_members": sum(1 for row in tracked if str(row["symbol"]) in quotes),
            "tracked_members": len(tracked),
            "members": live_members,
            "alerts": alerts,
        }

    def refresh_sector_members(
        self,
        sector: dict[str, object],
        period: str = "15m",
        limit: int = 180,
        max_member_bars: int = 30,
        on_progress: ProgressCallback | None = None,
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
        member_failed: str | None = None
        try:
            if sector.get("source") == "eastmoney_custom":
                members = self.provider.get_constituents(code)
            else:
                members = self.guolian_provider.get_constituents(str(sector["name"]), str(sector.get("kind") or "all"))
        except Exception as exc:
            members = self.read_members(code)
            if not members:
                raise
            member_failed = str(exc)[:160]
        quote_symbols = [str(row["symbol"]) for row in members if str(row["symbol"]).endswith(TRACKED_MARKET_SUFFIXES)]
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
        selected = [row for row in ranked if str(row["symbol"]).endswith(TRACKED_MARKET_SUFFIXES)][:max_member_bars]
        if on_progress:
            on_progress({"event": "planned", "total": len(selected) + 1})
        result = self._refresh_member_bars(selected, period=period, limit=limit, on_progress=on_progress)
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
            "member_failed": member_failed,
            "members": len(enriched),
            "selected": len(selected),
            **result,
        }

    def _refresh_member_bars(
        self,
        members: list[dict[str, object]],
        period: str,
        limit: int,
        on_progress: ProgressCallback | None = None,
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
                    if on_progress:
                        on_progress({"event": "completed", "item": symbol, "kind": "member"})
                except Exception as exc:
                    failed.append({"symbol": symbol, "error": str(exc)[:160]})
                    if on_progress:
                        on_progress({"event": "failed", "item": symbol, "kind": "member"})
        return {"completed": completed, "failed": failed}

    def _get_member_bars(self, symbol: str, period: str, limit: int) -> list[dict[str, object]]:
        if period in {"day", "week"}:
            get_period_bars = getattr(self.stock_provider, "get_period_bars", None)
            source_rows = (
                get_period_bars(symbol=symbol, period=period, limit=limit)
                if callable(get_period_bars)
                else self.stock_provider.get_bars(symbol)
            )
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
                for row in source_rows[-limit:]
            ]
        rows = self.stock_provider.get_minute_bars(symbol, period.removesuffix("m"), limit)
        if len(rows) >= min(limit, 100) or self.fallback_minute_provider is None:
            return rows
        fallback = self.fallback_minute_provider.get_minute_bars(symbol, period.removesuffix("m"), limit)
        return fallback if len(fallback) >= min(limit, 100) else rows

    def refresh_many(
        self,
        sectors: list[dict[str, object]],
        period: str = "15m",
        limit: int = 180,
        workers: int = 4,
        on_progress: ProgressCallback | None = None,
    ) -> dict[str, object]:
        watchlists = [row for row in sectors if row.get("kind") == "watchlist"]
        external = [row for row in sectors if row.get("kind") != "watchlist"]
        if watchlists and not external:
            return self._refresh_watchlist_many(watchlists, period=period, limit=limit, on_progress=on_progress)
        completed: list[str] = []
        failed: list[dict[str, str]] = []
        if watchlists:
            watchlist_result = self._refresh_watchlist_many(
                watchlists,
                period=period,
                limit=limit,
                on_progress=on_progress,
            )
            completed.extend(list(watchlist_result.get("completed") or []))
            failed.extend(list(watchlist_result.get("failed") or []))
        with ThreadPoolExecutor(max_workers=max(1, min(workers, 8))) as executor:
            futures = {
                executor.submit(
                    self.refresh_sector_members,
                    row,
                    period,
                    limit,
                    200 if row.get("source") == "eastmoney_custom" else 30,
                    **({"on_progress": on_progress} if on_progress else {}),
                ): str(row["code"])
                for row in external
            }
            for future in as_completed(futures):
                code = futures[future]
                try:
                    future.result()
                    completed.append(code)
                    if on_progress:
                        on_progress({"event": "completed", "item": code, "kind": "sector"})
                except Exception as exc:
                    failed.append({"code": code, "error": str(exc)[:160]})
                    if on_progress:
                        on_progress({"event": "failed", "item": code, "kind": "sector"})
        return {"completed": completed, "failed": failed}

    def _refresh_watchlist_many(
        self,
        sectors: list[dict[str, object]],
        period: str,
        limit: int,
        on_progress: ProgressCallback | None = None,
    ) -> dict[str, object]:
        members_by_code = {
            str(sector["code"]): self.guolian_provider.get_constituents(
                str(sector["name"]),
                str(sector.get("kind") or "watchlist"),
            )
            for sector in sectors
        }
        unique_members = {
            str(member["symbol"]): member
            for members in members_by_code.values()
            for member in members
            if str(member.get("symbol") or "").endswith(TRACKED_MARKET_SUFFIXES)
        }
        quotes: dict[str, dict[str, object]] = {}
        symbols = sorted(unique_members)
        if on_progress:
            on_progress({"event": "planned", "total": len(symbols) + len(sectors)})
        try:
            for index in range(0, len(symbols), 80):
                quotes.update(self.stock_provider.get_quotes(symbols[index : index + 80]))
        except Exception:
            quotes = {}
        for sector in sectors:
            enriched = [
                {
                    **member,
                    "name": (quotes.get(str(member["symbol"])) or {}).get("name") or member["name"],
                    "latest": (quotes.get(str(member["symbol"])) or {}).get("latest"),
                    "change_pct": _quote_pct((quotes.get(str(member["symbol"])) or {}).get("change_pct")),
                    "volume": (quotes.get(str(member["symbol"])) or {}).get("volume"),
                }
                for member in members_by_code[str(sector["code"])]
            ]
            self._write_json(self.root / f"{str(sector['code']).upper()}_members.json", enriched)
        bar_result = self._refresh_member_bars(
            list(unique_members.values()),
            period=period,
            limit=limit,
            on_progress=on_progress,
        )
        completed: list[str] = []
        failed: list[dict[str, str]] = []
        for sector in sectors:
            code = str(sector["code"])
            synthetic = _equal_weight_board_bars(
                code,
                str(sector["name"]),
                {
                    str(member["symbol"]): self.read_member_bars(str(member["symbol"]), period)
                    for member in members_by_code[code]
                },
                limit,
            )
            if synthetic:
                self._write_json(self.root / f"{code.upper()}_{period}.json", synthetic)
                self._write_json(self.root / f"{code.upper()}_{period}_meta.json", {"board_source": "member_equal_weight"})
                completed.append(code)
                if on_progress:
                    on_progress({"event": "completed", "item": code, "kind": "sector"})
            else:
                failed.append({"code": code, "error": "no constituent bars"})
                if on_progress:
                    on_progress({"event": "failed", "item": code, "kind": "sector"})
        return {
            "completed": completed,
            "failed": failed,
            "unique_members": len(unique_members),
            "member_completed": bar_result["completed"],
            "member_failed": bar_result["failed"],
        }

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
                    **_sector_strength(board_scan, bars, display_leading_count),
                }
            )
        strength_order = sorted(
            (row for row in rows if row.get("ready")),
            key=lambda row: (-float(row.get("strength_score") or 0), str(row.get("name"))),
        )
        strength_rank_by_code = {str(row.get("code")): index for index, row in enumerate(strength_order, start=1)}
        ranked = sorted(
            rows,
            key=lambda row: (
                not bool(row.get("ready")),
                -float(row.get("closest_ma_distance_pct")) if row.get("closest_ma_distance_pct") is not None else 999.0,
                -float(row.get("strength_score") or 0),
                str(row.get("name")),
            ),
        )
        for index, row in enumerate(ranked, start=1):
            row["strength_rank"] = strength_rank_by_code.get(str(row.get("code"))) if row.get("ready") else None
            row["ma_rank"] = index if row.get("ready") else None
        return ranked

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
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def _quote_pct(value: object) -> float | None:
    return round(float(value) * 100, 3) if value is not None else None


def _consistent_board_trend(bars: list[dict[str, object]], scan: dict[str, object]) -> str:
    closes = [float(row["close"]) for row in bars[-4:]]
    if len(closes) < 4:
        return str(scan.get("trend_direction") or "mixed")
    changes = [current - previous for previous, current in zip(closes, closes[1:])]
    up_count = sum(1 for value in changes if value > 0)
    down_count = sum(1 for value in changes if value < 0)
    short_slope = float(scan.get("short_ma_slope_pct") or 0)
    long_slope = float(scan.get("long_ma_slope_pct") or 0)
    if up_count >= 2 and not (short_slope < 0 and long_slope < 0):
        return "up"
    if down_count >= 2 and not (short_slope > 0 and long_slope > 0):
        return "down"
    return str(scan.get("trend_direction") or "mixed")


def _sector_strength(scan: dict[str, object], bars: list[dict[str, object]], leading_count: int) -> dict[str, object]:
    if not scan.get("ready"):
        return {
            "atr14_pct": 0.0,
            "near_threshold_pct": NEAR_MA_THRESHOLD_PCT,
            "closest_ma_distance_pct": None,
            "strength_score": 0.0,
        }
    distances = [
        float(level.get("distance_pct"))
        for level in (scan.get("ma_crosses") or {}).values()
        if level.get("distance_pct") is not None
    ]
    closest_signed_distance = min(distances, key=abs) if distances else None
    closest_distance = abs(closest_signed_distance) if closest_signed_distance is not None else 999.0
    near_threshold = adaptive_board_near_threshold_pct(bars)
    proximity_score = max(0.0, 1 - closest_distance / near_threshold) * 100
    momentum_score = 50.0
    momentum_score += float(scan.get("bar_change_pct") or 0) * 8
    momentum_score += float(scan.get("short_ma_slope_pct") or 0) * 40
    momentum_score += float(scan.get("long_ma_slope_pct") or 0) * 40
    trend = str(scan.get("trend_direction") or "mixed")
    momentum_score += 12 if trend == "up" else -12 if trend == "down" else 0
    momentum_score = min(100.0, max(0.0, momentum_score))
    leader_score = min(100.0, max(0, leading_count) * 12.5)
    strength_score = momentum_score * 0.5 + proximity_score * 0.3 + leader_score * 0.2
    return {
        "atr14_pct": round(atr_percent(bars), 3),
        "near_threshold_pct": near_threshold,
        "closest_ma_distance_pct": round(closest_signed_distance, 3) if closest_signed_distance is not None else None,
        "strength_score": round(min(100.0, max(0.0, strength_score)), 1),
    }


def _upsert_live_quote(
    bars: list[dict[str, object]],
    symbol: str,
    quote: dict[str, object],
    period: str,
) -> list[dict[str, object]]:
    latest = quote.get("latest")
    quote_time = str(quote.get("latest_time") or "")
    trade_date = _period_bucket(quote_time, period)
    if latest is None or not trade_date:
        return bars
    price = float(latest)
    if period == "week" and bars and _same_iso_week(trade_date, str(bars[-1]["trade_date"])):
        trade_date = str(bars[-1]["trade_date"])
    if bars and trade_date < str(bars[-1]["trade_date"]):
        return bars
    if bars and trade_date == str(bars[-1]["trade_date"]):
        last = bars[-1]
        high = max(float(last["high"]), price)
        low = min(float(last["low"]), price)
        if period in {"day", "week"}:
            high = float(quote.get("high") or high)
            low = float(quote.get("low") or low)
        updated = {
            **last,
            "high": high,
            "low": low,
            "close": price,
            "volume": quote.get("volume") if period in {"day", "week"} and quote.get("volume") is not None else last.get("volume", 0),
            "amount": quote.get("amount") if period in {"day", "week"} and quote.get("amount") is not None else last.get("amount"),
        }
        return [*bars[:-1], updated]
    open_price = float(quote.get("open") or price) if period in {"day", "week"} else price
    high = float(quote.get("high") or price) if period in {"day", "week"} else price
    low = float(quote.get("low") or price) if period in {"day", "week"} else price
    return [
        *bars,
        {
            "symbol": symbol,
            "trade_date": trade_date,
            "open": open_price,
            "high": high,
            "low": low,
            "close": price,
            "volume": int(float(quote.get("volume") or 0)) if period in {"day", "week"} else 0,
            "amount": quote.get("amount") if period in {"day", "week"} else 0,
        },
    ]


def _completed_bar_count(
    bars: list[dict[str, object]],
    quote: dict[str, object],
    period: str,
    *,
    now: datetime | None = None,
) -> int:
    if not bars:
        return 0
    if quote.get("latest") is not None:
        return max(0, len(bars) - 1)
    if period not in {"5m", "15m", "30m", "60m"}:
        return len(bars)
    current = now or datetime.now()
    completed = len(bars)
    while completed > 0:
        try:
            bar_end = datetime.fromisoformat(str(bars[completed - 1].get("trade_date") or ""))
        except ValueError:
            break
        if bar_end <= current:
            break
        completed -= 1
    return completed


def _period_bucket(value: str, period: str) -> str | None:
    if len(value) < 16:
        return None
    trade_date = value[:10]
    if period in {"day", "week"}:
        return trade_date
    try:
        size = int(period.removesuffix("m"))
        clock = int(value[11:13]) * 60 + int(value[14:16])
    except ValueError:
        return None
    if clock < 570 or (690 < clock < 780):
        return None
    session_start = 780 if clock >= 780 else 570
    session_end = 900 if clock >= 780 else 690
    elapsed = max(1, min(clock, session_end) - session_start)
    minutes = min(session_end, session_start + ((elapsed + size - 1) // size) * size)
    return f"{trade_date} {minutes // 60:02d}:{minutes % 60:02d}:00"


def _same_iso_week(left: str, right: str) -> bool:
    try:
        return datetime.fromisoformat(left[:10]).isocalendar()[:2] == datetime.fromisoformat(right[:10]).isocalendar()[:2]
    except ValueError:
        return False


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
