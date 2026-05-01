from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class MaReversionWMacdSignal:
    symbol: str
    time: str
    side: Side
    price: float
    quantity: int
    reason: str


@dataclass(frozen=True)
class _Row:
    symbol: str
    time: str
    open: float
    high: float
    low: float
    close: float


def ma_reversion_w_macd_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    deviation_threshold: float = -0.02,
    sell_deviation_threshold: float = 0.02,
    support_distance: float = 0.03,
    lookback: int = 34,
    confirmation_window: int = 8,
    paired_exit: bool = True,
) -> list[MaReversionWMacdSignal]:
    bars = [_to_row(row) for row in rows]
    bars = [bar for bar in bars if bar is not None]
    if len(bars) < 105:
        return []

    closes = [bar.close for bar in bars]
    lows = [bar.low for bar in bars]
    highs = [bar.high for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma77 = _sma(closes, 77)
    ma99 = _sma(closes, 99)
    hist = _macd_hist(closes)
    local_lows = _local_low_indexes(lows)
    local_highs = _local_high_indexes(highs)
    emitted_second_lows: set[int] = set()
    emitted_second_highs: set[int] = set()
    output: list[MaReversionWMacdSignal] = []
    open_buy_index: int | None = None
    recovered_after_buy = False

    for index in range(104, len(bars)):
        start = max(0, index - lookback)
        if paired_exit and open_buy_index is not None and _has_values((index,), ma7, ma13, hist):
            recovered_after_buy = recovered_after_buy or hist[index] > 0 or bars[index].close >= ma13[index]
            if (
                index - open_buy_index >= 3
                and recovered_after_buy
                and (bars[index].close < ma7[index] or _hist_contracts_down_to_zero(hist, index))
            ):
                output.append(
                    MaReversionWMacdSignal(
                        symbol=bars[index].symbol,
                        time=bars[index].time,
                        side=Side.SELL,
                        price=bars[index].close,
                        quantity=quantity,
                        reason="paired exit after W bottom as rebound momentum fades",
                    )
                )
                open_buy_index = None
                recovered_after_buy = False

        candidates = [point for point in local_lows if start <= point <= index]
        if len(candidates) >= 2:
            first_low, second_low = candidates[-2], candidates[-1]
            if (
                second_low - first_low >= 3
                and index - second_low <= confirmation_window
                and second_low not in emitted_second_lows
                and _has_values((first_low, second_low, index), ma7, ma13, ma77, ma99, hist)
            ):
                short_deviation = min(
                    (bars[second_low].close - ma7[second_low]) / ma7[second_low],
                    (bars[second_low].close - ma13[second_low]) / ma13[second_low],
                )
                support_gap = min(
                    abs(bars[second_low].close - ma77[second_low]) / ma77[second_low],
                    abs(bars[second_low].close - ma99[second_low]) / ma99[second_low],
                )
                neckline = max(highs[first_low : second_low + 1])
                if (
                    short_deviation <= deviation_threshold
                    and support_gap <= support_distance
                    and hist[second_low] > hist[first_low]
                    and _hist_contracts_to_zero(hist, index)
                    and (bars[index].close > ma7[index] or bars[index].close > neckline)
                ):
                    emitted_second_lows.add(second_low)
                    output.append(
                        MaReversionWMacdSignal(
                            symbol=bars[index].symbol,
                            time=bars[index].time,
                            side=Side.BUY,
                            price=bars[index].close,
                            quantity=quantity,
                            reason="ma reversion W bottom with MACD selling momentum contracting toward zero",
                        )
                    )
                    open_buy_index = index
                    recovered_after_buy = False

        candidates = [point for point in local_highs if start <= point <= index]
        if len(candidates) >= 2:
            first_high, second_high = candidates[-2], candidates[-1]
            if (
                second_high - first_high >= 3
                and index - second_high <= confirmation_window
                and second_high not in emitted_second_highs
                and _has_values((first_high, second_high, index), ma7, ma13, ma77, ma99, hist)
            ):
                long_deviation = max(
                    (bars[second_high].close - ma7[second_high]) / ma7[second_high],
                    (bars[second_high].close - ma13[second_high]) / ma13[second_high],
                )
                resistance_gap = min(
                    abs(bars[second_high].close - ma77[second_high]) / ma77[second_high],
                    abs(bars[second_high].close - ma99[second_high]) / ma99[second_high],
                )
                neckline = min(lows[first_high : second_high + 1])
                if (
                    long_deviation >= sell_deviation_threshold
                    and resistance_gap <= support_distance
                    and hist[second_high] < hist[first_high]
                    and _hist_contracts_down_to_zero(hist, index)
                    and (bars[index].close < ma7[index] or bars[index].close < neckline)
                ):
                    emitted_second_highs.add(second_high)
                    output.append(
                        MaReversionWMacdSignal(
                            symbol=bars[index].symbol,
                            time=bars[index].time,
                            side=Side.SELL,
                            price=bars[index].close,
                            quantity=quantity,
                            reason="ma reversion M top with MACD buying momentum contracting toward zero",
                        )
                    )
    return output


def _to_row(row: dict[str, Any]) -> _Row | None:
    try:
        return _Row(
            symbol=str(row["symbol"]),
            time=str(row["trade_date"]),
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _sma(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < window:
            output.append(None)
        else:
            window_values = values[index + 1 - window : index + 1]
            output.append(sum(window_values) / window)
    return output


def _ema(values: list[float], period: int) -> list[float]:
    multiplier = 2 / (period + 1)
    output: list[float] = []
    for index, value in enumerate(values):
        output.append(value if index == 0 else value * multiplier + output[index - 1] * (1 - multiplier))
    return output


def _macd_hist(closes: list[float]) -> list[float]:
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    dif = [short - long for short, long in zip(ema12, ema26)]
    dea = _ema(dif, 9)
    return [(dif_value - dea_value) * 2 for dif_value, dea_value in zip(dif, dea)]


def _local_low_indexes(lows: list[float]) -> list[int]:
    return [
        index
        for index in range(1, len(lows) - 1)
        if lows[index] <= lows[index - 1] and lows[index] <= lows[index + 1]
    ]


def _local_high_indexes(highs: list[float]) -> list[int]:
    return [
        index
        for index in range(1, len(highs) - 1)
        if highs[index] >= highs[index - 1] and highs[index] >= highs[index + 1]
    ]


def _has_values(indexes: tuple[int, ...], *series: list[float | None]) -> bool:
    for row in series:
        for index in indexes:
            if row[index] is None:
                return False
    return True


def _hist_contracts_to_zero(hist: list[float], index: int) -> bool:
    if index < 2:
        return False
    recent = hist[index - 2 : index + 1]
    return all(value < 0 for value in recent) and recent[0] < recent[1] < recent[2]


def _hist_contracts_down_to_zero(hist: list[float], index: int) -> bool:
    if index < 2:
        return False
    recent = hist[index - 2 : index + 1]
    return all(value > 0 for value in recent) and recent[0] > recent[1] > recent[2]
