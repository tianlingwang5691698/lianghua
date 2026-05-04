from datetime import date, timedelta

from packages.core.entities import Side
from packages.strategies.main_wave_trend_v2 import main_wave_trend_v2_signals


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


def test_main_wave_v2_buys_first_pullback_reclaim_not_initial_breakout() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    breakout = [122, 126, 130, 134]
    pullback = [131, 128, 126, 125, 126, 127]
    reclaim = [129, 132]
    closes = base + breakout + pullback + reclaim
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * len(pullback) + [16000, 19000]

    signals = main_wave_trend_v2_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05)

    assert len(signals) == 1
    assert signals[0].side == Side.BUY
    assert signals[0].price == 129
    assert signals[0].quality_label in {"主升买", "观察买"}


def test_main_wave_v2_rejects_chase_without_pullback() -> None:
    closes = [100 + index * 0.18 for index in range(115)] + [122, 126, 130, 134, 139, 145]
    volumes = [10000] * 115 + [18000, 19000, 21000, 22000, 23000, 24000]

    signals = main_wave_trend_v2_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05)

    assert signals == []


def test_main_wave_v2_sells_when_support_and_momentum_fail() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    closes = base + [122, 126, 130, 134, 131, 128, 126, 125, 126, 127, 129, 132, 131, 129, 126, 123]
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * 6 + [16000, 19000] + [10000] * 4

    signals = main_wave_trend_v2_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05)

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]


def test_main_wave_v2_sells_at_max_holding_days() -> None:
    base = [100 + index * 0.18 for index in range(115)]
    closes = base + [122, 126, 130, 134, 131, 128, 126, 125, 126, 127, 129, 132, 133, 134, 135]
    volumes = [10000] * len(base) + [18000, 19000, 21000, 22000] + [9000] * 6 + [22000, 25000, 12000, 12000, 12000]

    signals = main_wave_trend_v2_signals(make_rows(closes, volumes), reclaim_volume_multiplier=1.05, max_holding_days=2)

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[1].time == "2026-05-08"
    assert "timed exit" in signals[1].reason
