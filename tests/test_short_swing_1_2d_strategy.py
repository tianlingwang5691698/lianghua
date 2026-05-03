from datetime import date, timedelta

from packages.core.entities import Side
from packages.strategies.short_swing_1_2d import short_swing_1_2d_signals


def make_rows(closes: list[float], volumes: list[int] | None = None) -> list[dict[str, object]]:
    volume_rows = volumes or [10000] * len(closes)
    return [
        {
            "symbol": "000001.SZ",
            "trade_date": (date(2026, 1, 1) + timedelta(days=index)).isoformat(),
            "open": closes[index - 1] if index else close,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": volume_rows[index],
        }
        for index, close in enumerate(closes)
    ]


def test_short_swing_buys_volume_breakout_and_exits_next_days() -> None:
    base = [100 + index * 0.15 for index in range(35)]
    closes = base + [108.0, 111.0, 110.2]
    volumes = [10000] * 35 + [26000, 16000, 14000]

    signals = short_swing_1_2d_signals(make_rows(closes, volumes))

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[0].quality_score is not None
    assert signals[0].quality_label in {"强短", "观察短"}
    assert signals[1].reason in {
        "short swing take profit within 1-2 days",
        "short swing time exit after 1-2 days",
        "short swing exit as close loses MA5 momentum",
    }


def test_short_swing_rejects_overheated_breakout() -> None:
    base = [100 + index * 0.15 for index in range(35)]
    closes = base + [116.0]
    volumes = [10000] * 35 + [28000]

    signals = short_swing_1_2d_signals(make_rows(closes, volumes))

    assert signals == []
