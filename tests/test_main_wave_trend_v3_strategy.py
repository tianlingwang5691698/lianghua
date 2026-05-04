from datetime import date, timedelta

from packages.core.entities import Side
from packages.strategies.main_wave_trend_v3 import main_wave_trend_v3_signals


def make_rows(closes: list[float], volumes: list[int] | None = None) -> list[dict[str, object]]:
    volume_rows = volumes or [10000] * len(closes)
    return [
        {
            "symbol": "000001.SZ",
            "trade_date": (date(2026, 1, 1) + timedelta(days=index)).isoformat(),
            "open": close,
            "high": close + 0.6,
            "low": close - 0.6,
            "close": close,
            "volume": volume_rows[index],
        }
        for index, close in enumerate(closes)
    ]


def test_main_wave_v3_buys_only_high_quality_pullback_reclaim() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    breakout = [122, 126, 130, 134]
    pullback = [131, 128, 126, 125, 126, 127]
    reclaim = [129, 132]
    closes = base + breakout + pullback + reclaim
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * len(pullback) + [22000, 25000]

    signals = main_wave_trend_v3_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05)

    assert len(signals) == 1
    assert signals[0].side == Side.BUY
    assert signals[0].price == 129
    assert signals[0].quality_label == "主升买"
    assert signals[0].quality_score is not None and signals[0].quality_score >= 82


def test_main_wave_v3_rejects_reclaim_without_volume() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    closes = base + [122, 126, 130, 134, 131, 128, 126, 125, 126, 127, 129, 132]
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * 6 + [10000, 10000]

    signals = main_wave_trend_v3_signals(make_rows(closes, volumes))

    assert signals == []


def test_main_wave_v3_exits_early_failed_reclaim() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    closes = base + [122, 126, 130, 134, 131, 128, 126, 125, 126, 127, 129, 132, 129, 126, 125, 124]
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * 6 + [22000, 25000] + [10000] * 4

    signals = main_wave_trend_v3_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05)

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[1].price == 126


def test_main_wave_v3_sells_at_max_holding_days() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    closes = base + [122, 126, 130, 134, 131, 128, 126, 125, 126, 127, 129, 132, 133, 134, 135]
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * 6 + [22000, 25000, 12000, 12000, 12000]

    signals = main_wave_trend_v3_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05, max_holding_days=2)

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[1].time == "2026-05-08"
    assert "timed exit" in signals[1].reason
