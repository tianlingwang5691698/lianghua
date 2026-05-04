from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class MainWaveTrendV3Signal:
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


def main_wave_trend_v3_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    pullback_window: int = 12,
    volume_window: int = 20,
    breakout_lookback: int = 60,
    support_tolerance: float = 0.012,
    reclaim_volume_multiplier: float = 1.15,
    stop_loss_pct: float = 0.045,
    min_quality_score: float = 82.0,
) -> list[MainWaveTrendV3Signal]:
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
    output: list[MainWaveTrendV3Signal] = []
    in_position = False
    entry_price = 0.0
    peak_price = 0.0
    entry_index = 0

    for index in range(104, len(bars)):
        if not _has_values((index, index - 1, index - 5, index - 10), ma7, ma13, ma77, ma99, volume_ma):
            continue
        is_entry, score, label = _entry_quality(
            bars,
            highs,
            hist,
            index,
            ma7,
            ma13,
            ma77,
            ma99,
            volume_ma,
            pullback_window,
            breakout_lookback,
            support_tolerance,
            reclaim_volume_multiplier,
            min_quality_score,
        )
        if not in_position and is_entry:
            output.append(MainWaveTrendV3Signal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.BUY,
                price=bars[index].close,
                quantity=quantity,
                reason="main wave v3 pullback reclaim: strong trend, first support pullback, renewed volume and MACD improvement",
                quality_score=score,
                quality_label=label,
            ))
            in_position = True
            entry_price = bars[index].close
            peak_price = bars[index].close
            entry_index = index
            continue

        if in_position:
            peak_price = max(peak_price, bars[index].close)
            if _exit_trigger(bars, hist, index, ma7, ma13, ma77, entry_price, peak_price, index - entry_index, stop_loss_pct):
                output.append(MainWaveTrendV3Signal(
                    symbol=bars[index].symbol,
                    time=bars[index].time,
                    side=Side.SELL,
                    price=bars[index].close,
                    quantity=quantity,
                    reason="main wave v3 exit: support lost, momentum failed, or protective stop",
                ))
                in_position = False
    return output


def _entry_quality(
    bars: list[_Row],
    highs: list[float],
    hist: list[float],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma77: list[float | None],
    ma99: list[float | None],
    volume_ma: list[float | None],
    pullback_window: int,
    breakout_lookback: int,
    support_tolerance: float,
    reclaim_volume_multiplier: float,
    min_quality_score: float,
) -> tuple[bool, float, str]:
    if index < max(breakout_lookback + 1, pullback_window + 1, 110):
        return False, 0.0, "过滤"
    trend_stack = ma7[index] > ma13[index] > ma77[index] > ma99[index]  # type: ignore[operator]
    long_trend_rising = ma77[index] > ma77[index - 10] and ma99[index] >= ma99[index - 10]  # type: ignore[operator]
    prior_high = max(highs[index - breakout_lookback:index])
    has_prior_strength = prior_high > ma77[index] * 1.08 if ma77[index] else False  # type: ignore[operator]
    recent = range(index - pullback_window, index)
    touched_support = any(
        bars[i].low <= ma13[i] * (1 + support_tolerance) and bars[i].close >= ma77[i]
        for i in recent
        if _has_values((i,), ma13, ma77)
    )
    avoided_chase = bars[index].close <= prior_high * 1.03 if prior_high else False
    reclaimed_short_ma = (
        bars[index].close > ma7[index]
        and bars[index].close > ma13[index]
        and any(bars[i].close <= ma7[i] for i in range(max(0, index - 3), index) if _has_values((i,), ma7))
    )  # type: ignore[operator]
    volume_ratio = bars[index].volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
    volume_reclaims = volume_ratio >= reclaim_volume_multiplier
    macd_improves = hist[index] > hist[index - 1] and (hist[index] > 0 or hist[index - 1] > hist[index - 2])
    above_long_support = bars[index].close > ma77[index] and bars[index].close > ma99[index]  # type: ignore[operator]
    support_depth = min(
        abs(bars[index].close / ma13[index] - 1),
        abs(bars[index].close / ma7[index] - 1),
    )  # type: ignore[operator]
    not_overheated = bars[index].close <= ma13[index] * 1.035 and support_depth <= 0.035  # type: ignore[operator]
    score = _bounded(
        50
        + (12 if trend_stack else 0)
        + (10 if long_trend_rising else 0)
        + (10 if touched_support else 0)
        + (8 if volume_reclaims else 0)
        + (8 if macd_improves else 0)
        + min(max((0.05 - support_depth) / 0.05, 0), 1) * 12
    )
    passed = all((
        trend_stack,
        long_trend_rising,
        has_prior_strength,
        touched_support,
        avoided_chase,
        reclaimed_short_ma,
        volume_reclaims,
        macd_improves,
        above_long_support,
        not_overheated,
        score >= min_quality_score,
    ))
    return passed, round(score, 1), _quality_label(score)


def _exit_trigger(
    bars: list[_Row],
    hist: list[float],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma77: list[float | None],
    entry_price: float,
    peak_price: float,
    bars_held: int,
    stop_loss_pct: float,
) -> bool:
    if not _has_values((index, index - 1), ma7, ma13, ma77):
        return False
    if entry_price > 0 and bars[index].close <= entry_price * (1 - stop_loss_pct):
        return True
    early_failed = (
        1 <= bars_held <= 5
        and bars[index].close < entry_price * 0.985
        and bars[index].close < ma7[index]
        and hist[index] < hist[index - 1]
    )  # type: ignore[operator]
    if early_failed:
        return True
    if bars_held < 3:
        return False
    close_lost_ma13 = bars[index].close < ma13[index] and bars[index - 1].close < ma13[index - 1]  # type: ignore[operator]
    macd_weak = hist[index] < hist[index - 1] < hist[index - 2] if index >= 2 else False
    long_support_lost = bars[index].close < ma77[index] * 0.985  # type: ignore[operator]
    peak_gain = (peak_price - entry_price) / entry_price if entry_price else 0.0
    giveback = (peak_price - bars[index].close) / peak_price if peak_price else 0.0
    trailing_failed = peak_gain >= 0.10 and giveback >= 0.045 and close_lost_ma13
    return (close_lost_ma13 and macd_weak) or long_support_lost or trailing_failed


def _quality_label(score: float) -> str:
    if score >= 82:
        return "主升买"
    if score >= 70:
        return "观察买"
    return "过滤"


def _bounded(value: float) -> float:
    return min(100.0, max(0.0, value))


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
            output.append(sum(values[index + 1 - window:index + 1]) / window)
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
            if index < 0 or row[index] is None:
                return False
    return True
