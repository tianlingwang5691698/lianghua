from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class ShortSwingSignal:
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
    open: float
    high: float
    low: float
    close: float
    volume: float


def short_swing_1_2d_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    breakout_lookback: int = 10,
    volume_window: int = 20,
    target_pct: float = 0.05,
    stop_loss_pct: float = 0.03,
    max_hold_bars: int = 2,
) -> list[ShortSwingSignal]:
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    if len(bars) < 35:
        return []

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma5 = _sma(closes, 5)
    ma10 = _sma(closes, 10)
    ma20 = _sma(closes, 20)
    volume_ma = _sma(volumes, volume_window)
    hist = _macd_hist(closes)
    output: list[ShortSwingSignal] = []
    in_position = False
    entry_price = 0.0
    entry_index = 0

    for index in range(25, len(bars)):
        if not _has_values((index, index - 1), ma5, ma10, ma20, volume_ma):
            continue
        if not in_position:
            passed, score, label = _entry_quality(
                bars,
                index,
                ma5,
                ma10,
                ma20,
                volume_ma,
                hist,
                breakout_lookback,
            )
            if not passed:
                continue
            output.append(ShortSwingSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.BUY,
                price=bars[index].close,
                quantity=quantity,
                reason="short swing 1-2d volume breakout with intraday follow-through setup",
                quality_score=score,
                quality_label=label,
            ))
            in_position = True
            entry_price = bars[index].close
            entry_index = index
            continue

        bars_held = index - entry_index
        should_exit, reason = _exit_reason(
            bars[index],
            entry_price=entry_price,
            bars_held=bars_held,
            ma5=ma5[index],
            target_pct=target_pct,
            stop_loss_pct=stop_loss_pct,
            max_hold_bars=max_hold_bars,
        )
        if should_exit:
            output.append(ShortSwingSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.SELL,
                price=bars[index].close,
                quantity=quantity,
                reason=reason,
            ))
            in_position = False

    return output


def _entry_quality(
    bars: list[_Row],
    index: int,
    ma5: list[float | None],
    ma10: list[float | None],
    ma20: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
    breakout_lookback: int,
) -> tuple[bool, float, str]:
    previous_close = bars[index - 1].close
    pct_change = bars[index].close / previous_close - 1 if previous_close else 0.0
    previous_high = max(bar.high for bar in bars[max(0, index - breakout_lookback):index])
    breakout_ratio = bars[index].close / previous_high - 1 if previous_high else 0.0
    volume_ratio = bars[index].volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
    trend_ok = bars[index].close > ma5[index] > ma10[index] and ma10[index] >= ma20[index]  # type: ignore[operator]
    not_overheated = 0.02 <= pct_change <= 0.08
    breakout_ok = breakout_ratio >= 0.005
    volume_ok = volume_ratio >= 1.5
    macd_ok = hist[index] > hist[index - 1] and hist[index] > 0
    score = _bounded(
        40
        + min(max((breakout_ratio - 0.005) / 0.045, 0), 1) * 20
        + min(max((volume_ratio - 1.5) / 1.5, 0), 1) * 20
        + min(max((pct_change - 0.02) / 0.04, 0), 1) * 10
        + (10 if macd_ok else 0)
    )
    passed = trend_ok and not_overheated and breakout_ok and volume_ok and macd_ok
    return passed, round(score, 1), _quality_label(score)


def _exit_reason(
    bar: _Row,
    *,
    entry_price: float,
    bars_held: int,
    ma5: float | None,
    target_pct: float,
    stop_loss_pct: float,
    max_hold_bars: int,
) -> tuple[bool, str]:
    if entry_price <= 0:
        return False, ""
    return_rate = bar.close / entry_price - 1
    if return_rate >= target_pct:
        return True, "short swing take profit within 1-2 days"
    if return_rate <= -stop_loss_pct:
        return True, "short swing protective stop"
    if ma5 is not None and bar.close < ma5:
        return True, "short swing exit as close loses MA5 momentum"
    if bars_held >= max_hold_bars:
        return True, "short swing time exit after 1-2 days"
    return False, ""


def _quality_label(score: float) -> str:
    if score >= 75:
        return "强短"
    if score >= 60:
        return "观察短"
    return "过滤"


def _to_row(row: dict[str, Any]) -> _Row | None:
    try:
        return _Row(
            symbol=str(row["symbol"]),
            time=str(row["trade_date"]),
            open=float(row["open"]),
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
            if row[index] is None:
                return False
    return True


def _bounded(value: float) -> float:
    return min(100.0, max(0.0, value))
