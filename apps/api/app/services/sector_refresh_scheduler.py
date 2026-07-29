from __future__ import annotations

import asyncio
from datetime import datetime, time
from threading import Lock
from zoneinfo import ZoneInfo

from app.api import sector_tracker as sector_tracker_api
from app.core.config import settings


SHANGHAI = ZoneInfo("Asia/Shanghai")


class SectorRefreshScheduler:
    def __init__(
        self,
        *,
        interval_seconds: float | None = None,
        refresh_callback=sector_tracker_api.run_periodic_refresh,
        enabled: bool | None = None,
    ) -> None:
        self.interval_seconds = max(interval_seconds or settings.sector_tracker_auto_refresh_seconds, 60.0)
        self.refresh_callback = refresh_callback
        self.enabled = settings.sector_tracker_auto_refresh_enabled if enabled is None else enabled
        self._lock = Lock()
        self._last_refresh_at: datetime | None = None
        self._last_error: str | None = None

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "interval_seconds": self.interval_seconds,
                "last_refresh_at": self._last_refresh_at.isoformat(timespec="seconds") if self._last_refresh_at else None,
                "last_error": self._last_error,
            }

    async def run_forever(self) -> None:
        while True:
            ran = await self.tick()
            await asyncio.sleep(min(30.0, self.interval_seconds / 4) if ran else 60.0)

    async def tick(self, current: datetime | None = None) -> bool:
        wait_seconds = self._next_wait_seconds(current or datetime.now(SHANGHAI))
        if wait_seconds > 0:
            return False
        return await self.run_once()

    async def run_once(self) -> bool:
        try:
            await asyncio.to_thread(self.refresh_callback)
            with self._lock:
                self._last_refresh_at = datetime.now(SHANGHAI)
                self._last_error = None
            return True
        except Exception as exc:
            with self._lock:
                self._last_error = str(exc)[:240]
            return False

    def _next_wait_seconds(self, current: datetime) -> float:
        if not self.enabled:
            return 60.0
        if not _is_market_window(current):
            return 60.0
        with self._lock:
            if self._last_refresh_at is None:
                return 0.0
            elapsed = (current - self._last_refresh_at).total_seconds()
        if elapsed >= self.interval_seconds:
            return 0.0
        return max(5.0, self.interval_seconds - elapsed)


def _is_market_window(current: datetime) -> bool:
    if current.weekday() >= 5:
        return False
    current_time = current.time()
    return time(9, 30) <= current_time <= time(11, 30) or time(13, 0) <= current_time <= time(15, 0)
