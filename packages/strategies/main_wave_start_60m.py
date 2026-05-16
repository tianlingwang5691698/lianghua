from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class MainWaveStart60mSignal:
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


def main_wave_start_60m_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    breakout_lookback: int = 20,
    compression_lookback: int = 8,
    max_compression_pct: float = 0.11,
    min_breakout_pct: float = 0.006,
    volume_window: int = 20,
    min_volume_ratio: float = 1.15,
    ma_alignment_tolerance_pct: float = 0.0,
    min_ma13_slope: float = 0.001,
    min_ma34_slope: float = 0.0,
    min_macd_hist_pct: float = -0.003,
    min_close_position: float = 0.58,
    confirmation_lookback: int = 4,
    retest_tolerance_pct: float = 0.018,
    max_failed_retest_pct: float = 0.026,
    confirmation_breakout_pct: float = 0.002,
    min_retest_rebound_pct: float = 0.0,
    semi_confirmation_enabled: bool = False,
    min_hold_above_breakout_bars: int = 2,
    continuation_entry_enabled: bool = False,
    continuation_lookback: int = 3,
    continuation_min_gain_pct: float = 0.018,
    continuation_max_pullback_pct: float = 0.035,
    target_pct: float = 0.095,
    stop_loss_pct: float = 0.024,
    trailing_activation_pct: float = 0.055,
    trailing_giveback_pct: float = 0.026,
    breakeven_activation_pct: float = 0.03,
    breakeven_floor_pct: float = 0.006,
    early_failure_bars: int = 0,
    early_failure_return_pct: float = -0.006,
    early_failure_peak_pct: float = 0.018,
    profit_lock_activation_pct: float = 0.0,
    profit_lock_floor_pct: float = 0.0,
    max_hold_bars: int = 18,
) -> list[MainWaveStart60mSignal]:
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    min_bars = max(55, breakout_lookback + compression_lookback + volume_window + 5)
    if len(bars) < min_bars:
        return []

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    volume_ma = _sma(volumes, volume_window)
    hist = _macd_hist(closes)
    output: list[MainWaveStart60mSignal] = []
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
                compression_lookback=compression_lookback,
                max_compression_pct=max_compression_pct,
                min_breakout_pct=min_breakout_pct,
                min_volume_ratio=min_volume_ratio,
                ma_alignment_tolerance_pct=ma_alignment_tolerance_pct,
                min_ma13_slope=min_ma13_slope,
                min_ma34_slope=min_ma34_slope,
                min_macd_hist_pct=min_macd_hist_pct,
                min_close_position=min_close_position,
                confirmation_lookback=confirmation_lookback,
                retest_tolerance_pct=retest_tolerance_pct,
                max_failed_retest_pct=max_failed_retest_pct,
                confirmation_breakout_pct=confirmation_breakout_pct,
                min_retest_rebound_pct=min_retest_rebound_pct,
                semi_confirmation_enabled=semi_confirmation_enabled,
                min_hold_above_breakout_bars=min_hold_above_breakout_bars,
                continuation_entry_enabled=continuation_entry_enabled,
                continuation_lookback=continuation_lookback,
                continuation_min_gain_pct=continuation_min_gain_pct,
                continuation_max_pullback_pct=continuation_max_pullback_pct,
            )
            if not passed:
                continue
            output.append(MainWaveStart60mSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.BUY,
                price=bars[index].close,
                quantity=quantity,
                reason="60m main wave start: breakout retest confirmation with volume and MACD expansion",
                quality_score=score,
                quality_label=label,
            ))
            in_position = True
            entry_price = bars[index].close
            peak_price = bars[index].close
            entry_index = index
            continue

        peak_price = max(peak_price, bars[index].high)
        should_exit, reason, price = _exit_reason(
            bars[index],
            hist[index],
            hist[index - 1],
            entry_price=entry_price,
            peak_price=peak_price,
            bars_held=index - entry_index,
            ma13=ma13[index],
            target_pct=target_pct,
            stop_loss_pct=stop_loss_pct,
            trailing_activation_pct=trailing_activation_pct,
            trailing_giveback_pct=trailing_giveback_pct,
            breakeven_activation_pct=breakeven_activation_pct,
            breakeven_floor_pct=breakeven_floor_pct,
            early_failure_bars=early_failure_bars,
            early_failure_return_pct=early_failure_return_pct,
            early_failure_peak_pct=early_failure_peak_pct,
            profit_lock_activation_pct=profit_lock_activation_pct,
            profit_lock_floor_pct=profit_lock_floor_pct,
            max_hold_bars=max_hold_bars,
        )
        if should_exit:
            output.append(MainWaveStart60mSignal(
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
    compression_lookback: int,
    max_compression_pct: float,
    min_breakout_pct: float,
    min_volume_ratio: float,
    ma_alignment_tolerance_pct: float,
    min_ma13_slope: float,
    min_ma34_slope: float,
    min_macd_hist_pct: float,
    min_close_position: float,
    confirmation_lookback: int,
    retest_tolerance_pct: float,
    max_failed_retest_pct: float,
    confirmation_breakout_pct: float,
    min_retest_rebound_pct: float,
    semi_confirmation_enabled: bool,
    min_hold_above_breakout_bars: int,
    continuation_entry_enabled: bool,
    continuation_lookback: int,
    continuation_min_gain_pct: float,
    continuation_max_pullback_pct: float,
) -> tuple[bool, float, str]:
    bar = bars[index]
    volume_ratio = bar.volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
    trend_ok = bar.close > ma7[index] and ma7[index] >= ma13[index] * (1 - ma_alignment_tolerance_pct) and ma13[index] >= ma34[index] * (1 - ma_alignment_tolerance_pct)  # type: ignore[operator]
    slope_ok = _slope_ok(ma13, index, 3, min_ma13_slope) and _slope_ok(ma34, index, 5, min_ma34_slope)
    macd_ok = hist[index] / bar.close >= min_macd_hist_pct and hist[index] > hist[index - 1] and hist[index] > min(hist[index - 3:index])
    close_position = (bar.close - bar.low) / (bar.high - bar.low) if bar.high > bar.low else 0.0
    setup = _confirmed_breakout_setup(
        bars,
        index,
        breakout_lookback=breakout_lookback,
        compression_lookback=compression_lookback,
        max_compression_pct=max_compression_pct,
        min_breakout_pct=min_breakout_pct,
        confirmation_lookback=confirmation_lookback,
        retest_tolerance_pct=retest_tolerance_pct,
        max_failed_retest_pct=max_failed_retest_pct,
        confirmation_breakout_pct=confirmation_breakout_pct,
        min_retest_rebound_pct=min_retest_rebound_pct,
        semi_confirmation_enabled=semi_confirmation_enabled,
        min_hold_above_breakout_bars=min_hold_above_breakout_bars,
        continuation_entry_enabled=continuation_entry_enabled,
        continuation_lookback=continuation_lookback,
        continuation_min_gain_pct=continuation_min_gain_pct,
        continuation_max_pullback_pct=continuation_max_pullback_pct,
    )
    if setup is None:
        return False, 0.0, "D"
    compression = setup["compression"]
    breakout_pct = setup["breakout_pct"]
    retest_depth = setup["retest_depth"]
    passed = (
        volume_ratio >= min_volume_ratio
        and trend_ok
        and slope_ok
        and macd_ok
        and close_position >= min_close_position
    )
    score = _bounded(
        35
        + min(max((max_compression_pct - compression) / max(max_compression_pct, 0.001), 0), 1) * 16
        + min(max(breakout_pct / 0.04, 0), 1) * 18
        + min(max((volume_ratio - min_volume_ratio) / 1.2, 0), 1) * 16
        + (10 if trend_ok else 0)
        + (8 if slope_ok else 0)
        + (8 if macd_ok else 0)
        + min(max(close_position - min_close_position, 0), 1) * 6
        + min(max((max_failed_retest_pct - retest_depth) / max(max_failed_retest_pct, 0.001), 0), 1) * 8
    )
    return passed, round(score, 1), _quality_label(score)


def _confirmed_breakout_setup(
    bars: list[_Row],
    index: int,
    *,
    breakout_lookback: int,
    compression_lookback: int,
    max_compression_pct: float,
    min_breakout_pct: float,
    confirmation_lookback: int,
    retest_tolerance_pct: float,
    max_failed_retest_pct: float,
    confirmation_breakout_pct: float,
    min_retest_rebound_pct: float,
    semi_confirmation_enabled: bool = False,
    min_hold_above_breakout_bars: int = 2,
    continuation_entry_enabled: bool = False,
    continuation_lookback: int = 3,
    continuation_min_gain_pct: float = 0.018,
    continuation_max_pullback_pct: float = 0.035,
) -> dict[str, float] | None:
    if confirmation_lookback <= 0:
        return _breakout_setup_at(
            bars,
            index,
            breakout_lookback=breakout_lookback,
            compression_lookback=compression_lookback,
            max_compression_pct=max_compression_pct,
            min_breakout_pct=min_breakout_pct,
        )
    start = max(0, index - confirmation_lookback)
    for breakout_index in range(index - 1, start - 1, -1):
        setup = _breakout_setup_at(
            bars,
            breakout_index,
            breakout_lookback=breakout_lookback,
            compression_lookback=compression_lookback,
            max_compression_pct=max_compression_pct,
            min_breakout_pct=min_breakout_pct,
        )
        if setup is None:
            continue
        breakout_level = setup["breakout_level"]
        pullback = bars[breakout_index + 1:index]
        if not pullback:
            continue
        lowest_low = min(row.low for row in pullback)
        touched_support = any(row.low <= breakout_level * (1 + retest_tolerance_pct) for row in pullback)
        failed_retest = lowest_low < breakout_level * (1 - max_failed_retest_pct)
        confirm_close = bars[index].close >= breakout_level * (1 + confirmation_breakout_pct)
        retest_rebound = bars[index].close / lowest_low - 1 if lowest_low > 0 else 0.0
        rebound_confirmed = retest_rebound >= min_retest_rebound_pct
        if touched_support and not failed_retest and confirm_close and rebound_confirmed:
            return {**setup, "retest_depth": max(0.0, breakout_level / lowest_low - 1 if lowest_low > 0 else 1.0)}
        if semi_confirmation_enabled and _semi_confirmed_breakout(
            bars,
            index,
            breakout_index=breakout_index,
            breakout_level=breakout_level,
            max_failed_retest_pct=max_failed_retest_pct,
            confirmation_breakout_pct=confirmation_breakout_pct,
            min_hold_above_breakout_bars=min_hold_above_breakout_bars,
        ):
            return {**setup, "retest_depth": max(0.0, breakout_level / lowest_low - 1 if lowest_low > 0 else 1.0)}
        if continuation_entry_enabled and _continuation_breakout(
            bars,
            index,
            breakout_index=breakout_index,
            breakout_level=breakout_level,
            max_failed_retest_pct=max_failed_retest_pct,
            continuation_lookback=continuation_lookback,
            continuation_min_gain_pct=continuation_min_gain_pct,
            continuation_max_pullback_pct=continuation_max_pullback_pct,
        ):
            return {**setup, "retest_depth": max(0.0, breakout_level / lowest_low - 1 if lowest_low > 0 else 1.0)}
    return None


def _semi_confirmed_breakout(
    bars: list[_Row],
    index: int,
    *,
    breakout_index: int,
    breakout_level: float,
    max_failed_retest_pct: float,
    confirmation_breakout_pct: float,
    min_hold_above_breakout_bars: int,
) -> bool:
    post_breakout = bars[breakout_index + 1:index + 1]
    if len(post_breakout) < max(1, min_hold_above_breakout_bars):
        return False
    failed_retest = min(row.low for row in post_breakout) < breakout_level * (1 - max_failed_retest_pct)
    held_above = sum(1 for row in post_breakout if row.close >= breakout_level) >= min_hold_above_breakout_bars
    confirm_close = bars[index].close >= breakout_level * (1 + confirmation_breakout_pct)
    return not failed_retest and held_above and confirm_close


def _continuation_breakout(
    bars: list[_Row],
    index: int,
    *,
    breakout_index: int,
    breakout_level: float,
    max_failed_retest_pct: float,
    continuation_lookback: int,
    continuation_min_gain_pct: float,
    continuation_max_pullback_pct: float,
) -> bool:
    post_breakout = bars[breakout_index + 1:index + 1]
    if len(post_breakout) < max(2, continuation_lookback):
        return False
    failed_retest = min(row.low for row in post_breakout) < breakout_level * (1 - max_failed_retest_pct)
    if failed_retest:
        return False
    current = bars[index]
    prior_window = post_breakout[-continuation_lookback:-1]
    if not prior_window:
        return False
    prior_high_close = max(row.close for row in prior_window)
    window_peak = max(row.high for row in post_breakout[-continuation_lookback:])
    window_low = min(row.low for row in post_breakout[-continuation_lookback:])
    pullback_pct = window_peak / window_low - 1 if window_low > 0 else 1.0
    gained_enough = current.close / breakout_level - 1 >= continuation_min_gain_pct if breakout_level > 0 else False
    return current.close >= prior_high_close and gained_enough and pullback_pct <= continuation_max_pullback_pct


def _breakout_setup_at(
    bars: list[_Row],
    index: int,
    *,
    breakout_lookback: int,
    compression_lookback: int,
    max_compression_pct: float,
    min_breakout_pct: float,
) -> dict[str, float] | None:
    bar = bars[index]
    prior = bars[max(0, index - breakout_lookback):index]
    base = bars[max(0, index - compression_lookback):index]
    if not prior or not base:
        return None
    prior_high = max(row.high for row in prior)
    base_high = max(row.high for row in base)
    base_low = min(row.low for row in base)
    base_mid = (base_high + base_low) / 2
    compression = (base_high - base_low) / base_mid if base_mid > 0 else 1.0
    breakout_pct = bar.close / prior_high - 1 if prior_high > 0 else 0.0
    if compression > max_compression_pct or breakout_pct < min_breakout_pct:
        return None
    return {
        "breakout_level": prior_high,
        "compression": compression,
        "breakout_pct": breakout_pct,
        "retest_depth": 0.0,
    }


def _exit_reason(
    bar: _Row,
    hist: float,
    previous_hist: float,
    *,
    entry_price: float,
    peak_price: float,
    bars_held: int,
    ma13: float | None,
    target_pct: float,
    stop_loss_pct: float,
    trailing_activation_pct: float,
    trailing_giveback_pct: float,
    breakeven_activation_pct: float,
    breakeven_floor_pct: float,
    early_failure_bars: int,
    early_failure_return_pct: float,
    early_failure_peak_pct: float,
    profit_lock_activation_pct: float,
    profit_lock_floor_pct: float,
    max_hold_bars: int,
) -> tuple[bool, str, float]:
    if entry_price <= 0:
        return False, "", bar.close
    target_price = entry_price * (1 + target_pct)
    stop_price = entry_price * (1 - stop_loss_pct)
    if bar.high >= target_price:
        return True, f"60m main wave target {target_pct:.1%}", target_price
    if bar.low <= stop_price:
        return True, f"60m main wave stop {stop_loss_pct:.1%}", stop_price
    current_return = bar.close / entry_price - 1
    peak_return = peak_price / entry_price - 1
    if early_failure_bars > 0 and bars_held >= early_failure_bars and peak_return < early_failure_peak_pct and current_return <= early_failure_return_pct:
        return True, "60m main wave early failure", bar.close
    if profit_lock_activation_pct > 0 and peak_return >= profit_lock_activation_pct and current_return <= profit_lock_floor_pct:
        return True, "60m main wave profit lock", bar.close
    if peak_price > entry_price * (1 + breakeven_activation_pct) and current_return <= breakeven_floor_pct:
        return True, "60m main wave breakeven floor", bar.close
    if peak_price > entry_price * (1 + trailing_activation_pct) and bar.close <= peak_price * (1 - trailing_giveback_pct):
        return True, "60m main wave trailing giveback", bar.close
    if bars_held >= 4 and ma13 is not None and bar.close < ma13 * 0.985 and hist < previous_hist:
        return True, "60m main wave lost MA13 momentum", bar.close
    if bars_held >= max_hold_bars:
        return True, "60m main wave max hold", bar.close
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


def _slope_ok(values: list[float | None], index: int, bars: int, min_slope: float) -> bool:
    previous_index = index - bars
    if previous_index < 0 or values[index] is None or values[previous_index] is None:
        return False
    previous = values[previous_index]
    current = values[index]
    return bool(previous and current and current / previous - 1 >= min_slope)


def _bounded(value: float) -> float:
    return max(0.0, min(100.0, value))


def _quality_label(score: float) -> str:
    if score >= 82:
        return "主升强"
    if score >= 68:
        return "主升观察"
    return "过滤"
