from datetime import date, timedelta

from packages.core.entities import Side
from packages.strategies.main_wave_trend import main_wave_trend_signals


def make_rows(closes: list[float], volumes: list[int] | None = None) -> list[dict[str, object]]:
    volume_rows = volumes or [10000] * len(closes)
    return [
        {
            "symbol": "000001.SZ",
            "trade_date": (date(2026, 1, 1) + timedelta(days=index)).isoformat(),
            "open": close,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "volume": volume_rows[index],
        }
        for index, close in enumerate(closes)
    ]


def test_main_wave_trend_buys_breakout_in_bullish_stack() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 127]
    volumes = [10000] * 120 + [10000, 10000, 18000]

    signals = main_wave_trend_signals(make_rows(closes, volumes), volume_multiplier=1.1)

    assert len(signals) == 1
    assert signals[0].side == Side.BUY
    assert signals[0].price == 127
    assert signals[0].quality_score is not None
    assert signals[0].quality_label in {"强买", "观察买"}


def test_main_wave_trend_rejects_breakout_without_volume() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 127]

    signals = main_wave_trend_signals(make_rows(closes), volume_multiplier=1.1)

    assert signals == []


def test_main_wave_trend_rejects_weak_breakout_margin() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 124.7]
    volumes = [10000] * 120 + [10000, 10000, 18000]

    signals = main_wave_trend_signals(make_rows(closes, volumes), volume_multiplier=1.1)

    assert signals == []


def test_main_wave_trend_sells_when_trend_support_breaks() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 127, 126, 125, 112]
    volumes = [10000] * 120 + [10000, 10000, 18000, 10000, 10000, 10000]

    signals = main_wave_trend_signals(make_rows(closes, volumes), volume_multiplier=1.1)

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[1].price == 112


def test_main_wave_trend_default_does_not_sell_small_daily_pullback() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 127, 126, 125, 124, 123, 122, 123, 124, 123, 122]
    volumes = [10000] * 120 + [10000, 10000, 18000] + [10000] * 9

    signals = main_wave_trend_signals(make_rows(closes, volumes), volume_multiplier=1.1)

    assert [signal.side for signal in signals] == [Side.BUY]


def test_main_wave_trend_default_waits_for_real_wave_before_long_support_exit() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 127, 126, 125, 124, 123, 122, 121, 120, 119]
    volumes = [10000] * 120 + [10000, 10000, 18000] + [10000] * 8

    signals = main_wave_trend_signals(make_rows(closes, volumes), volume_multiplier=1.1)

    assert [signal.side for signal in signals] == [Side.BUY]


def test_main_wave_trend_stop_loss_can_exit_before_long_support_breaks() -> None:
    closes = [100 + index * 0.12 for index in range(120)] + [122, 124, 127, 121]
    volumes = [10000] * 120 + [10000, 10000, 18000, 10000]

    signals = main_wave_trend_signals(
        make_rows(closes, volumes),
        volume_multiplier=1.1,
        exit_mode="ma77",
        stop_loss_pct=0.04,
    )

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[1].price == 121
