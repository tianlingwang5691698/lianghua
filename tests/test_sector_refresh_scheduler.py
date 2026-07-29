import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.services.sector_refresh_scheduler import SectorRefreshScheduler


SHANGHAI = ZoneInfo("Asia/Shanghai")


def test_sector_refresh_scheduler_ticks_in_market_window() -> None:
    calls: list[str] = []
    scheduler = SectorRefreshScheduler(
        interval_seconds=900,
        refresh_callback=lambda: calls.append("refresh"),
        enabled=True,
    )
    current = datetime(2026, 7, 29, 10, 0, tzinfo=SHANGHAI)

    assert scheduler._next_wait_seconds(current) == 0.0
    assert asyncio.run(scheduler.tick(current)) is True
    assert calls == ["refresh"]
    assert scheduler.status()["last_refresh_at"] is not None


def test_sector_refresh_scheduler_skips_when_market_closed() -> None:
    calls: list[str] = []
    scheduler = SectorRefreshScheduler(
        interval_seconds=900,
        refresh_callback=lambda: calls.append("refresh"),
        enabled=True,
    )
    current = datetime(2026, 7, 25, 10, 0, tzinfo=SHANGHAI)

    assert scheduler._next_wait_seconds(current) == 60.0
    assert asyncio.run(scheduler.tick(current)) is False
    assert calls == []


def test_sector_refresh_scheduler_waits_for_interval() -> None:
    calls: list[str] = []
    scheduler = SectorRefreshScheduler(
        interval_seconds=900,
        refresh_callback=lambda: calls.append("refresh"),
        enabled=True,
    )
    current = datetime(2026, 7, 29, 10, 0, tzinfo=SHANGHAI)
    scheduler._last_refresh_at = current - timedelta(minutes=10)

    assert scheduler._next_wait_seconds(current) == 300.0
    assert asyncio.run(scheduler.tick(current)) is False
    assert calls == []
