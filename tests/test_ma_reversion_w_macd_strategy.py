from datetime import date, timedelta

from packages.core.entities import Side
from packages.strategies.ma_reversion_w_macd import ma_reversion_w_macd_signals


def make_rows(closes: list[float]) -> list[dict[str, object]]:
    return [
        {
            "symbol": "000001.SZ",
            "trade_date": (date(2026, 1, 1) + timedelta(days=index)).isoformat(),
            "open": close,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 10000,
        }
        for index, close in enumerate(closes)
    ]


def test_ma_reversion_w_macd_allows_second_price_low_to_break_first_low() -> None:
    closes = [100] * 100 + [100, 99, 97, 95, 97, 101, 103, 102, 101, 100, 98, 97, 98, 99, 100, 101]

    signals = ma_reversion_w_macd_signals(make_rows(closes))

    assert len(signals) == 1
    assert signals[0].side == Side.BUY
    assert signals[0].price == 100


def test_ma_reversion_w_macd_pairs_buy_with_rebound_exit() -> None:
    closes = [100] * 100 + [100, 99, 97, 95, 97, 101, 103, 102, 101, 100, 98, 97, 98, 99, 100, 101, 102, 103, 102, 101, 100, 99]

    signals = ma_reversion_w_macd_signals(make_rows(closes))

    assert [signal.side for signal in signals] == [Side.BUY, Side.SELL]
    assert signals[1].reason == "paired exit after W bottom as rebound momentum fades"


def test_ma_reversion_w_macd_requires_macd_histogram_to_contract_to_zero() -> None:
    closes = [100] * 100 + [100, 99, 97, 95, 97, 101, 103, 102, 101, 100, 98, 96, 95, 94, 93, 92]

    signals = ma_reversion_w_macd_signals(make_rows(closes))

    assert signals == []


def test_ma_reversion_w_macd_emits_mirrored_sell_signal() -> None:
    closes = [100] * 100 + [100, 101, 103, 105, 103, 99, 97, 98, 99, 100, 102, 103, 102, 101, 100, 99]

    signals = ma_reversion_w_macd_signals(make_rows(closes))

    assert len(signals) == 1
    assert signals[0].side == Side.SELL
    assert signals[0].price == 100


def test_ma_reversion_w_macd_sell_requires_macd_histogram_to_contract_down_to_zero() -> None:
    closes = [100] * 100 + [100, 101, 103, 105, 103, 99, 97, 98, 99, 100, 102, 104, 105, 106, 107, 108]

    signals = ma_reversion_w_macd_signals(make_rows(closes))

    assert signals == []
