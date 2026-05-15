from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class VolumeRetest60mSignal:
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


def volume_retest_60m_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    breakout_lookback: int = 20,
    retest_lookback: int = 6,
    volume_window: int = 20,
    min_breakout_pct: float = 0.006,
    min_breakout_volume_ratio: float = 1.25,
    retest_tolerance_pct: float = 0.025,
    max_failed_retest_pct: float = 0.018,
    restart_breakout_pct: float = 0.002,
    min_restart_volume_ratio: float = 0.95,
    min_restart_body_pct: float = 0.004,
    min_retest_rebound_pct: float = 0.012,
    min_retest_close_hold_pct: float = -0.006,
    ma_alignment_tolerance_pct: float = 0.006,
    min_ma13_slope: float = -0.001,
    min_close_position: float = 0.52,
    min_macd_hist_pct: float = -0.006,
    target_pct: float = 0.08,
    stop_loss_pct: float = 0.022,
    trailing_activation_pct: float = 0.05,
    trailing_giveback_pct: float = 0.022,
    time_stop_bars: int = 10,
    max_hold_bars: int = 18,
) -> list[VolumeRetest60mSignal]:
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    min_bars = max(55, breakout_lookback + retest_lookback + volume_window + 5)
    if len(bars) < min_bars:
        return []

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    volume_ma = _sma(volumes, volume_window)
    hist = _macd_hist(closes)
    output: list[VolumeRetest60mSignal] = []
    in_position = False
    entry_price = 0.0
    peak_price = 0.0
    entry_index = 0

    for index in range(min_bars - 1, len(bars)):
        if not _has_values((index, index - 1, index - 3), ma7, ma13, ma34, volume_ma):
            continue
        if not in_position:
            passed, score, label = _entry_quality(
                bars,
                index,
                ma7,
                ma13,
                ma34,
                volume_ma,
                hist,
                breakout_lookback=breakout_lookback,
                retest_lookback=retest_lookback,
                min_breakout_pct=min_breakout_pct,
                min_breakout_volume_ratio=min_breakout_volume_ratio,
                retest_tolerance_pct=retest_tolerance_pct,
                max_failed_retest_pct=max_failed_retest_pct,
                restart_breakout_pct=restart_breakout_pct,
                min_restart_volume_ratio=min_restart_volume_ratio,
                min_restart_body_pct=min_restart_body_pct,
                min_retest_rebound_pct=min_retest_rebound_pct,
                min_retest_close_hold_pct=min_retest_close_hold_pct,
                ma_alignment_tolerance_pct=ma_alignment_tolerance_pct,
                min_ma13_slope=min_ma13_slope,
                min_close_position=min_close_position,
                min_macd_hist_pct=min_macd_hist_pct,
            )
            if not passed:
                continue
            output.append(VolumeRetest60mSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.BUY,
                price=bars[index].close,
                quantity=quantity,
                reason="60m volume retest entry: volume breakout, retest holds, restart confirmation",
                quality_score=score,
                quality_label=label,
            ))
            in_position = True
            entry_price = bars[index].close
            peak_price = bars[index].close
            entry_index = index
            continue

        peak_price = max(peak_price, bars[index].close)
        should_exit, reason, price = _exit_reason(
            bars[index],
            entry_price=entry_price,
            peak_price=peak_price,
            bars_held=index - entry_index,
            ma13=ma13[index],
            hist=hist[index],
            target_pct=target_pct,
            stop_loss_pct=stop_loss_pct,
            trailing_activation_pct=trailing_activation_pct,
            trailing_giveback_pct=trailing_giveback_pct,
            time_stop_bars=time_stop_bars,
            max_hold_bars=max_hold_bars,
        )
        if should_exit:
            output.append(VolumeRetest60mSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.SELL,
                price=price,
                quantity=quantity,
                reason=reason,
            ))
            in_position = False
    return output


def _entry_quality(
    bars: list[_Row],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma34: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
    *,
    breakout_lookback: int,
    retest_lookback: int,
    min_breakout_pct: float,
    min_breakout_volume_ratio: float,
    retest_tolerance_pct: float,
    max_failed_retest_pct: float,
    restart_breakout_pct: float,
    min_restart_volume_ratio: float,
    min_restart_body_pct: float,
    min_retest_rebound_pct: float,
    min_retest_close_hold_pct: float,
    ma_alignment_tolerance_pct: float,
    min_ma13_slope: float,
    min_close_position: float,
    min_macd_hist_pct: float,
) -> tuple[bool, float, str]:
    setup = _volume_retest_setup(
        bars,
        index,
        volume_ma,
        breakout_lookback=breakout_lookback,
        retest_lookback=retest_lookback,
        min_breakout_pct=min_breakout_pct,
        min_breakout_volume_ratio=min_breakout_volume_ratio,
        retest_tolerance_pct=retest_tolerance_pct,
        max_failed_retest_pct=max_failed_retest_pct,
        restart_breakout_pct=restart_breakout_pct,
        min_restart_volume_ratio=min_restart_volume_ratio,
        min_restart_body_pct=min_restart_body_pct,
        min_retest_rebound_pct=min_retest_rebound_pct,
        min_retest_close_hold_pct=min_retest_close_hold_pct,
    )
    if setup is None:
        return False, 0.0, "D"
    bar = bars[index]
    trend_ok = bar.close > ma7[index] and ma7[index] >= ma13[index] * (1 - ma_alignment_tolerance_pct) and ma13[index] >= ma34[index] * (1 - ma_alignment_tolerance_pct)  # type: ignore[operator]
    slope_ok = _slope_ok(ma13, index, 4, min_ma13_slope)
    macd_ok = hist[index] / bar.close >= min_macd_hist_pct and hist[index] > hist[index - 1] and hist[index] > min(hist[index - 3:index])
    close_position = (bar.close - bar.low) / (bar.high - bar.low) if bar.high > bar.low else 0.0
    close_ok = close_position >= min_close_position
    score = _bounded(
        35
        + min(max(setup["breakout_pct"] / 0.05, 0), 1) * 18
        + min(max((setup["breakout_volume_ratio"] - min_breakout_volume_ratio) / 1.2, 0), 1) * 16
        + min(max((setup["restart_volume_ratio"] - min_restart_volume_ratio) / 1.0, 0), 1) * 10
        + min(max(setup["restart_body_pct"] / 0.025, 0), 1) * 8
        + min(max(setup["retest_rebound_pct"] / 0.06, 0), 1) * 8
        + min(max((max_failed_retest_pct - setup["failed_retest_pct"]) / max(max_failed_retest_pct, 0.001), 0), 1) * 10
        + (10 if trend_ok else 0)
        + (8 if slope_ok else 0)
        + (8 if macd_ok else 0)
        + min(max(close_position - min_close_position, 0), 1) * 6
    )
    return trend_ok and slope_ok and macd_ok and close_ok, round(score, 1), _quality_label(score)


def _volume_retest_setup(
    bars: list[_Row],
    index: int,
    volume_ma: list[float | None],
    *,
    breakout_lookback: int,
    retest_lookback: int,
    min_breakout_pct: float,
    min_breakout_volume_ratio: float,
    retest_tolerance_pct: float,
    max_failed_retest_pct: float,
    restart_breakout_pct: float,
    min_restart_volume_ratio: float,
    min_restart_body_pct: float,
    min_retest_rebound_pct: float,
    min_retest_close_hold_pct: float,
) -> dict[str, float] | None:
    start = max(breakout_lookback, index - retest_lookback)
    for breakout_index in range(start, index):
        if volume_ma[breakout_index] in (None, 0):
            continue
        prior_high = max(bar.high for bar in bars[breakout_index - breakout_lookback:breakout_index])
        breakout_bar = bars[breakout_index]
        breakout_pct = breakout_bar.close / prior_high - 1 if prior_high else 0.0
        breakout_volume_ratio = breakout_bar.volume / volume_ma[breakout_index]  # type: ignore[operator]
        if breakout_pct < min_breakout_pct or breakout_volume_ratio < min_breakout_volume_ratio:
            continue
        retest_bars = bars[breakout_index + 1:index]
        if not retest_bars:
            continue
        retest_low = min(bar.low for bar in retest_bars)
        retest_close_hold_pct = min(bar.close / prior_high - 1 for bar in retest_bars if prior_high)
        touched_platform = retest_low <= prior_high * (1 + retest_tolerance_pct)
        failed_retest_pct = prior_high / retest_low - 1 if retest_low else 1.0
        if not touched_platform or failed_retest_pct > max_failed_retest_pct or retest_close_hold_pct < min_retest_close_hold_pct:
            continue
        restart_level = max(bar.close for bar in retest_bars)
        restart_bar = bars[index]
        restart_volume_ratio = restart_bar.volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
        restart_body_pct = restart_bar.close / restart_bar.open - 1 if restart_bar.open else 0.0
        retest_rebound_pct = restart_bar.close / retest_low - 1 if retest_low else 0.0
        restarted = restart_bar.close >= restart_level * (1 + restart_breakout_pct) and restart_body_pct >= min_restart_body_pct
        if restarted and restart_volume_ratio >= min_restart_volume_ratio and retest_rebound_pct >= min_retest_rebound_pct:
            return {
                "breakout_pct": breakout_pct,
                "breakout_volume_ratio": breakout_volume_ratio,
                "failed_retest_pct": failed_retest_pct,
                "restart_volume_ratio": restart_volume_ratio,
                "restart_body_pct": restart_body_pct,
                "retest_rebound_pct": retest_rebound_pct,
                "retest_close_hold_pct": retest_close_hold_pct,
            }
    return None


def _exit_reason(
    bar: _Row,
    *,
    entry_price: float,
    peak_price: float,
    bars_held: int,
    ma13: float | None,
    hist: float,
    target_pct: float,
    stop_loss_pct: float,
    trailing_activation_pct: float,
    trailing_giveback_pct: float,
    time_stop_bars: int,
    max_hold_bars: int,
) -> tuple[bool, str, float]:
    target_price = entry_price * (1 + target_pct)
    stop_price = entry_price * (1 - stop_loss_pct)
    if bar.high >= target_price:
        return True, f"60m volume retest target {target_pct:.1%}", target_price
    if bar.low <= stop_price:
        return True, f"60m volume retest stop {stop_loss_pct:.1%}", stop_price
    runup = peak_price / entry_price - 1 if entry_price else 0.0
    giveback = bar.close / peak_price - 1 if peak_price else 0.0
    if runup >= trailing_activation_pct and giveback <= -trailing_giveback_pct:
        return True, "60m volume retest trailing giveback", bar.close
    current_return = bar.close / entry_price - 1 if entry_price else 0.0
    if bars_held >= time_stop_bars and current_return < target_pct * 0.35:
        return True, "60m volume retest time stop", bar.close
    if ma13 and bars_held >= 3 and bar.close < ma13 * 0.99 and hist < 0:
        return True, "60m volume retest lost MA13", bar.close
    if bars_held >= max_hold_bars:
        return True, "60m volume retest max hold", bar.close
    return False, "", bar.close


def _to_row(item: dict[str, Any]) -> _Row | None:
    try:
        return _Row(
            symbol=str(item.get("symbol") or ""),
            time=str(item.get("trade_date") or item.get("time") or ""),
            open=float(item["open"]),
            high=float(item["high"]),
            low=float(item["low"]),
            close=float(item["close"]),
            volume=float(item.get("volume") or 0),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _sma(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = []
    total = 0.0
    for index, value in enumerate(values):
        total += value
        if index >= window:
            total -= values[index - window]
        output.append(total / window if index + 1 >= window else None)
    return output


def _macd_hist(closes: list[float]) -> list[float]:
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    dif = [a - b for a, b in zip(ema12, ema26)]
    dea = _ema(dif, 9)
    return [(d - e) * 2 for d, e in zip(dif, dea)]


def _ema(values: list[float], window: int) -> list[float]:
    if not values:
        return []
    alpha = 2 / (window + 1)
    output = [values[0]]
    for value in values[1:]:
        output.append(value * alpha + output[-1] * (1 - alpha))
    return output


def _has_values(indices: tuple[int, ...], *series: list[float | None]) -> bool:
    return all(index >= 0 and index < len(item) and item[index] is not None for item in series for index in indices)


def _slope_ok(series: list[float | None], index: int, bars: int, min_slope: float) -> bool:
    if index - bars < 0 or series[index] is None or series[index - bars] is None:
        return False
    start = series[index - bars]
    end = series[index]
    return bool(start and end and end / start - 1 >= min_slope)


def _bounded(value: float) -> float:
    return max(0.0, min(100.0, value))


def _quality_label(score: float) -> str:
    if score >= 82:
        return "A"
    if score >= 68:
        return "B"
    if score >= 55:
        return "C"
    return "D"
