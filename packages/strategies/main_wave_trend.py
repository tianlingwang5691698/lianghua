from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class MainWaveTrendSignal:
    symbol: str
    time: str
    side: Side
    price: float
    quantity: int
    reason: str
    quality_score: float | None = None
    quality_label: str | None = None


@dataclass(frozen=True)
class _Row:
    symbol: str
    time: str
    high: float
    low: float
    close: float
    volume: float


def main_wave_trend_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    breakout_lookback: int = 20,
    volume_window: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
) -> list[MainWaveTrendSignal]:
    bars = [_to_row(row) for row in rows]
    bars = [bar for bar in bars if bar is not None]
    if len(bars) < 120:
        return []

    closes = [bar.close for bar in bars]
    highs = [bar.high for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma77 = _sma(closes, 77)
    ma99 = _sma(closes, 99)
    volume_ma = _sma(volumes, volume_window)
    hist = _macd_hist(closes)
    output: list[MainWaveTrendSignal] = []
    in_position = False
    entry_price = 0.0
    entry_index = 0
    peak_price = 0.0

    for index in range(104, len(bars)):
        if not _has_values((index, index - 1), ma7, ma13, ma77, ma99, volume_ma):
            continue

        is_entry, quality_score, quality_label = _main_wave_entry_quality(
            bars,
            highs,
            hist,
            index,
            ma7,
            ma13,
            ma77,
            ma99,
            volume_ma,
            breakout_lookback,
            volume_multiplier,
        )
        if not in_position and is_entry:
            output.append(
                MainWaveTrendSignal(
                    symbol=bars[index].symbol,
                    time=bars[index].time,
                    side=Side.BUY,
                    price=bars[index].close,
                    quantity=quantity,
                    reason="main wave trend confirmed breakout with bullish MA stack, rising short MAs, volume expansion, and MACD strength",
                    quality_score=quality_score,
                    quality_label=quality_label,
                )
            )
            in_position = True
            entry_price = bars[index].close
            entry_index = index
            peak_price = bars[index].close
            continue

        if in_position:
            peak_price = max(peak_price, bars[index].close)
        if in_position and _is_main_wave_exit(
            bars,
            hist,
            index,
            ma7,
            ma13,
            ma77,
            entry_price,
            peak_price,
            index - entry_index,
            exit_mode,
            stop_loss_pct,
        ):
            output.append(
                MainWaveTrendSignal(
                    symbol=bars[index].symbol,
                    time=bars[index].time,
                    side=Side.SELL,
                    price=bars[index].close,
                    quantity=quantity,
                    reason="main wave exit after confirmed trend failure or protective stop",
                )
            )
            in_position = False

    return output


def normalize_main_wave_params(
    *,
    breakout_lookback: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
) -> dict[str, object]:
    safe_exit_mode = exit_mode if exit_mode in {"any", "ma13_macd", "ma7_cross", "ma77"} else "any"
    return {
        "breakout_lookback": min(max(breakout_lookback, 5), 120),
        "volume_multiplier": min(max(volume_multiplier, 0.5), 5.0),
        "exit_mode": safe_exit_mode,
        "stop_loss_pct": min(max(stop_loss_pct, 0.0), 0.3),
    }


def _is_main_wave_entry(
    bars: list[_Row],
    highs: list[float],
    hist: list[float],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma77: list[float | None],
    ma99: list[float | None],
    volume_ma: list[float | None],
    breakout_lookback: int,
    volume_multiplier: float,
) -> bool:
    return _main_wave_entry_quality(
        bars,
        highs,
        hist,
        index,
        ma7,
        ma13,
        ma77,
        ma99,
        volume_ma,
        breakout_lookback,
        volume_multiplier,
    )[0]


def _main_wave_entry_quality(
    bars: list[_Row],
    highs: list[float],
    hist: list[float],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma77: list[float | None],
    ma99: list[float | None],
    volume_ma: list[float | None],
    breakout_lookback: int,
    volume_multiplier: float,
) -> tuple[bool, float, str]:
    if index < breakout_lookback + 1:
        return False, 0.0, "过滤"
    trend_stack = ma7[index] > ma13[index] > ma77[index] > ma99[index]  # type: ignore[operator]
    short_ma_rising = ma7[index] > ma7[index - 3] and ma13[index] > ma13[index - 5] if index >= 109 else False  # type: ignore[operator]
    long_ma_rising = ma77[index] > ma77[index - 10] and ma99[index] >= ma99[index - 10] if index >= 114 else False  # type: ignore[operator]
    previous_high = max(highs[index - breakout_lookback : index])
    breakout_ratio = bars[index].close / previous_high - 1 if previous_high else 0.0
    breakout = breakout_ratio >= 0.01
    volume_ratio = bars[index].volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
    volume_expands = volume_ratio >= volume_multiplier
    recent_hist_peak = max(hist[max(0, index - 5) : index])
    hist_ratio = hist[index] / recent_hist_peak if recent_hist_peak > 0 else 0.0
    macd_strength = hist[index] > 0 and hist[index] >= hist[index - 1] and hist_ratio >= 0.9
    ma_spread = ma7[index] / ma99[index] - 1 if ma99[index] else 0.0  # type: ignore[operator]
    score = _bounded(
        45
        + min(max((breakout_ratio - 0.01) / 0.06, 0), 1) * 18
        + min(max((volume_ratio - volume_multiplier) / max(volume_multiplier, 0.01), 0), 1) * 16
        + min(max((hist_ratio - 0.9) / 0.4, 0), 1) * 12
        + min(max(ma_spread / 0.18, 0), 1) * 9
    )
    passed = trend_stack and short_ma_rising and long_ma_rising and breakout and volume_expands and macd_strength
    return passed, round(score, 1), _quality_label(score)


def _quality_label(score: float) -> str:
    if score >= 80:
        return "强买"
    if score >= 65:
        return "观察买"
    return "过滤"


def _bounded(value: float) -> float:
    return min(100.0, max(0.0, value))


def _is_main_wave_exit(
    bars: list[_Row],
    hist: list[float],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma77: list[float | None],
    entry_price: float,
    peak_price: float,
    bars_held: int,
    exit_mode: str,
    stop_loss_pct: float,
) -> bool:
    if not _has_values((index, index - 1), ma7, ma13, ma77):
        return False
    active_stop_loss = stop_loss_pct if stop_loss_pct > 0 else 0.08
    if entry_price > 0 and bars[index].close <= entry_price * (1 - active_stop_loss):
        return True
    confirmed = bars_held >= 10
    weak_ma13 = (
        confirmed
        and bars[index].close < ma13[index]
        and hist[index] < 0
        and hist[index] < hist[index - 1] < hist[index - 2]
        if index >= 2
        else False
    )  # type: ignore[operator]
    short_cross_down = (
        confirmed
        and bars[index].close < ma13[index]
        and hist[index] < 0
        and ma7[index - 1] >= ma13[index - 1]
        and ma7[index] < ma13[index]
    )  # type: ignore[operator]
    lost_long_support = bars[index].close < ma77[index] * 0.97  # type: ignore[operator]
    peak_gain = (peak_price - entry_price) / entry_price if entry_price else 0.0
    peak_drawdown = (peak_price - bars[index].close) / peak_price if peak_price else 0.0
    confirmed_main_wave = peak_gain >= 0.12
    trend_take_profit = confirmed and peak_gain >= 0.12 and peak_drawdown >= 0.05 and bars[index].close < ma13[index]  # type: ignore[operator]
    if exit_mode == "ma13_macd":
        return weak_ma13
    if exit_mode == "ma7_cross":
        return short_cross_down
    if exit_mode == "ma77":
        return lost_long_support
    return (lost_long_support and confirmed_main_wave) or trend_take_profit


def _to_row(row: dict[str, Any]) -> _Row | None:
    try:
        return _Row(
            symbol=str(row["symbol"]),
            time=str(row["trade_date"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=float(row["volume"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _sma(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < window:
            output.append(None)
        else:
            output.append(sum(values[index + 1 - window : index + 1]) / window)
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


def _has_values(indexes: tuple[int, ...], *series: list[float | None]) -> bool:
    for row in series:
        for index in indexes:
            if row[index] is None:
                return False
    return True
