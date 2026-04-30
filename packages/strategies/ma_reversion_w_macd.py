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
    support_distance: float = 0.03,
    lookback: int = 34,
    confirmation_window: int = 8,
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
    emitted_second_lows: set[int] = set()
    output: list[MaReversionWMacdSignal] = []

    for index in range(104, len(bars)):
        start = max(0, index - lookback)
        candidates = [point for point in local_lows if start <= point <= index]
        if len(candidates) < 2:
            continue
        first_low, second_low = candidates[-2], candidates[-1]
        if second_low - first_low < 3 or index - second_low > confirmation_window:
            continue
        if second_low in emitted_second_lows:
            continue
        if not _has_values((first_low, second_low, index), ma7, ma13, ma77, ma99, hist):
            continue

        short_deviation = min(
            (bars[second_low].close - ma7[second_low]) / ma7[second_low],
            (bars[second_low].close - ma13[second_low]) / ma13[second_low],
        )
        if short_deviation > deviation_threshold:
            continue

        support_gap = min(
            abs(bars[second_low].close - ma77[second_low]) / ma77[second_low],
            abs(bars[second_low].close - ma99[second_low]) / ma99[second_low],
        )
        if support_gap > support_distance:
            continue

        if hist[second_low] <= hist[first_low]:
            continue
        if not _hist_contracts_to_zero(hist, index):
            continue

        neckline = max(highs[first_low : second_low + 1])
        if bars[index].close <= ma7[index] and bars[index].close <= neckline:
            continue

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
