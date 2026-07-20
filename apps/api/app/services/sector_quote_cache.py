from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from math import ceil
import random
from threading import Lock
import time
from zoneinfo import ZoneInfo

from app.core.config import settings
from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider


UniverseLoader = Callable[[], dict[str, list[str]]]
MarketSession = Callable[[], bool]


class SectorQuoteCache:
    def __init__(
        self,
        provider: TencentQuoteProvider,
        universe_loader: UniverseLoader,
        *,
        focus_seconds: float = 3.0,
        background_seconds: float = 10.0,
        focus_ttl_seconds: float = 30.0,
        batch_size: int = 80,
        max_backoff_seconds: float = 30.0,
        market_session: MarketSession | None = None,
    ) -> None:
        self.provider = provider
        self.universe_loader = universe_loader
        self.focus_seconds = max(focus_seconds, 1.0)
        self.background_seconds = max(background_seconds, self.focus_seconds)
        self.focus_ttl_seconds = max(focus_ttl_seconds, self.focus_seconds * 2)
        self.batch_size = max(1, min(batch_size, 80))
        self.max_backoff_seconds = max(max_backoff_seconds, 5.0)
        self.market_session = market_session or _is_market_session
        self._lock = Lock()
        self._quotes: dict[str, dict[str, object]] = {}
        self._boards: dict[str, list[str]] = {}
        self._symbols: list[str] = []
        self._focused_until: dict[str, float] = {}
        self._focused_symbols_until: dict[str, float] = {}
        self._universe_active = False
        self._universe_loaded_at = 0.0
        self._focus_index = 0
        self._background_index = 0
        self._next_focus_at = 0.0
        self._next_background_at = 0.0
        self._backoff_until = 0.0
        self._failure_count = 0
        self._last_success_at: str | None = None
        self._last_error: str | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._wake: asyncio.Event | None = None

    def focus(self, board_code: str) -> None:
        with self._lock:
            self._focused_until[board_code.upper()] = time.monotonic() + self.focus_ttl_seconds
        self._notify()

    def activate_universe(self) -> None:
        with self._lock:
            self._universe_active = True
        self._notify()

    def deactivate_universe(self) -> None:
        with self._lock:
            self._universe_active = False

    def focus_symbols(self, symbols: list[str]) -> None:
        expires_at = time.monotonic() + self.focus_ttl_seconds
        with self._lock:
            for symbol in symbols:
                self._focused_symbols_until[str(symbol)] = expires_at
        self._notify()

    def quotes(self) -> dict[str, dict[str, object]]:
        with self._lock:
            return {symbol: dict(quote) for symbol, quote in self._quotes.items()}

    def status(self) -> dict[str, object]:
        now = time.monotonic()
        with self._lock:
            focused = self._active_focus_codes(now)
            return {
                "mode": "shared_tencent",
                "focus_seconds": self.focus_seconds,
                "background_seconds": self.background_seconds,
                "batch_size": self.batch_size,
                "symbols": len(self._symbols),
                "quoted": len(self._quotes),
                "focused_boards": len(focused),
                "focused_symbols": len(self._active_direct_symbols(now)),
                "failure_count": self._failure_count,
                "backoff_seconds": round(max(0.0, self._backoff_until - now), 1),
                "last_success_at": self._last_success_at,
                "last_error": self._last_error,
            }

    async def run_forever(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        while True:
            if not self._is_active():
                self._wake.clear()
                if not self._is_active():
                    await self._wake.wait()
                continue
            await asyncio.to_thread(self.poll_once)
            try:
                self._wake.clear()
                await asyncio.wait_for(self._wake.wait(), timeout=0.25)
            except TimeoutError:
                pass

    def poll_once(self, now: float | None = None) -> bool:
        current = now if now is not None else time.monotonic()
        self._refresh_universe(current)
        batch = self._next_batch(current)
        if not batch:
            return False
        try:
            quotes = self.provider.get_quotes(batch)
            if not quotes:
                raise RuntimeError("tencent quote batch returned empty")
        except Exception as exc:
            self._record_failure(current, exc)
            return False
        with self._lock:
            self._quotes.update(quotes)
            self._failure_count = 0
            self._backoff_until = 0.0
            self._last_error = None
            self._last_success_at = datetime.now().isoformat(timespec="seconds")
        return True

    def _refresh_universe(self, now: float) -> None:
        with self._lock:
            needs_refresh = not self._symbols or now - self._universe_loaded_at >= 60.0
        if not needs_refresh:
            return
        boards = {
            str(code).upper(): sorted({str(symbol) for symbol in symbols if symbol})
            for code, symbols in self.universe_loader().items()
        }
        symbols = sorted({symbol for rows in boards.values() for symbol in rows})
        with self._lock:
            self._boards = boards
            self._symbols = symbols
            self._universe_loaded_at = now
            self._focus_index %= max(1, ceil(len(self._focus_symbols(now)) / self.batch_size))
            self._background_index %= max(1, ceil(len(symbols) / self.batch_size))

    def _next_batch(self, now: float) -> list[str]:
        with self._lock:
            if now < self._backoff_until:
                return []
            focus_symbols = self._focus_symbols(now)
            focus_batches = _batches(focus_symbols, self.batch_size)
            if focus_batches and now >= self._next_focus_at:
                batch = focus_batches[self._focus_index % len(focus_batches)]
                self._focus_index = (self._focus_index + 1) % len(focus_batches)
                focus_seconds = self.focus_seconds if self.market_session() else 30.0
                self._next_focus_at = now + focus_seconds / len(focus_batches)
                return batch
            focused = set(focus_symbols)
            background_batches = _batches([symbol for symbol in self._symbols if symbol not in focused], self.batch_size)
            if background_batches and now >= self._next_background_at:
                batch = background_batches[self._background_index % len(background_batches)]
                self._background_index = (self._background_index + 1) % len(background_batches)
                background_seconds = self.background_seconds if self.market_session() else 60.0
                self._next_background_at = now + background_seconds / len(background_batches)
                return batch
        return []

    def _record_failure(self, now: float, exc: Exception) -> None:
        with self._lock:
            self._failure_count += 1
            delay = min(self.max_backoff_seconds, 5.0 * (2 ** (self._failure_count - 1)))
            self._backoff_until = now + delay + random.uniform(0.0, 0.5)
            self._last_error = str(exc)[:160]

    def _is_active(self) -> bool:
        now = time.monotonic()
        with self._lock:
            return self._universe_active or bool(self._active_focus_codes(now)) or bool(self._active_direct_symbols(now))

    def _active_focus_codes(self, now: float) -> list[str]:
        expired = [code for code, until in self._focused_until.items() if until <= now]
        for code in expired:
            self._focused_until.pop(code, None)
        return list(self._focused_until)

    def _focus_symbols(self, now: float) -> list[str]:
        return sorted(
            {
                symbol
                for code in self._active_focus_codes(now)
                for symbol in self._boards.get(code, [])
            }
            | set(self._active_direct_symbols(now))
        )

    def _active_direct_symbols(self, now: float) -> list[str]:
        expired = [symbol for symbol, until in self._focused_symbols_until.items() if until <= now]
        for symbol in expired:
            self._focused_symbols_until.pop(symbol, None)
        return list(self._focused_symbols_until)

    def _notify(self) -> None:
        if self._loop is not None and self._wake is not None:
            self._loop.call_soon_threadsafe(self._wake.set)


def _batches(symbols: list[str], size: int) -> list[list[str]]:
    return [symbols[index : index + size] for index in range(0, len(symbols), size)]


def _load_sector_universe() -> dict[str, list[str]]:
    from app.api.sector_tracker import _store

    store = _store()
    return {
        str(sector["code"]): [str(member["symbol"]) for member in store.read_members(str(sector["code"]))]
        for sector in store.read_catalog()
    }


def _is_market_session() -> bool:
    shanghai = datetime.now(ZoneInfo("Asia/Shanghai"))
    if shanghai.weekday() >= 5:
        return False
    minute = shanghai.hour * 60 + shanghai.minute
    return 9 * 60 + 15 <= minute <= 11 * 60 + 35 or 12 * 60 + 55 <= minute <= 15 * 60 + 5


sector_quote_cache = SectorQuoteCache(
    TencentQuoteProvider(TencentQuoteConfig(enabled=True, timeout=settings.market_data_live_quote_timeout + 2)),
    _load_sector_universe,
    focus_seconds=settings.sector_quote_focus_seconds,
    background_seconds=settings.sector_quote_background_seconds,
    focus_ttl_seconds=settings.sector_quote_focus_ttl_seconds,
    batch_size=settings.sector_quote_batch_size,
    max_backoff_seconds=settings.sector_quote_max_backoff_seconds,
)
