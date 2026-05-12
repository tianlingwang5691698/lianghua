from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class ShortQuickSignal:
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


def short_quick_v1_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    volume_window: int = 20,
    breakout_lookback: int = 12,
    min_volume_ratio: float = 1.25,
    min_reclaim_pct: float = 0.002,
    max_chase_pct: float = 0.035,
    pullback_lookback: int = 0,
    pullback_ma_pct: float = 0.0,
    momentum_lookback: int = 0,
    min_momentum_pct: float = -1.0,
    max_momentum_pct: float = 1.0,
    min_macd_hist_pct: float = -1.0,
    allow_soft_trend: bool = False,
    retest_lookback: int = 0,
    retest_tolerance_pct: float = 0.0,
    secondary_start_enabled: bool = False,
    secondary_start_lookback: int = 12,
    secondary_pullback_pct: float = 0.035,
    secondary_min_rebound_pct: float = 0.006,
    ignition_lookback_sessions: int = 0,
    min_ignition_return_pct: float = 0.0,
    min_ignition_volume_ratio: float = 0.0,
    max_bars_after_ignition: int = 0,
    consolidation_bars: int = 8,
    max_consolidation_range_pct: float = 0.08,
    min_close_position: float = 0.62,
    max_upper_shadow_pct: float = 0.018,
    slope_bars: int = 3,
    min_ma13_slope: float = 0.0,
    min_ma34_slope: float = -0.002,
    target_pct: float = 0.025,
    intrabar_target_enabled: bool = False,
    stop_loss_pct: float = 0.018,
    trailing_activation_pct: float = 0.015,
    trailing_giveback_pct: float = 0.012,
    breakeven_activation_pct: float = 0.0,
    breakeven_floor_pct: float = 0.0,
    momentum_exit_min_return_pct: float = -1.0,
    exit_mode: str = "managed",
    max_hold_bars: int = 12,
    runner_min_bars: int = 0,
    runner_max_hold_bars: int = 0,
) -> list[ShortQuickSignal]:
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    if len(bars) < max(45, volume_window + breakout_lookback + 5):
        return []

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    volume_ma = _sma(volumes, volume_window)
    hist = _macd_hist(closes)
    ignition_flags = _daily_ignition_flags(
        bars,
        lookback_sessions=ignition_lookback_sessions,
        min_return_pct=min_ignition_return_pct,
        min_volume_ratio=min_ignition_volume_ratio,
        max_bars_after=max_bars_after_ignition,
    )
    output: list[ShortQuickSignal] = []
    in_position = False
    entry_price = 0.0
    entry_index = 0
    peak_price = 0.0

    for index in range(40, len(bars)):
        if not _has_values((index, index - 1), ma7, ma13, ma34, volume_ma):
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
                breakout_lookback,
                min_volume_ratio,
                min_reclaim_pct,
                max_chase_pct,
                pullback_lookback,
                pullback_ma_pct,
                momentum_lookback,
                min_momentum_pct,
                max_momentum_pct,
                min_macd_hist_pct,
                allow_soft_trend,
                retest_lookback,
                retest_tolerance_pct,
                secondary_start_enabled,
                secondary_start_lookback,
                secondary_pullback_pct,
                secondary_min_rebound_pct,
                ignition_flags[index],
                consolidation_bars,
                max_consolidation_range_pct,
                min_close_position,
                max_upper_shadow_pct,
                slope_bars,
                min_ma13_slope,
                min_ma34_slope,
            )
            if not passed:
                continue
            output.append(ShortQuickSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.BUY,
                price=bars[index].close,
                quantity=quantity,
                reason="short quick v1 entry: compact trend reclaim with volume and MACD follow-through",
                quality_score=score,
                quality_label=label,
            ))
            in_position = True
            entry_price = bars[index].close
            peak_price = bars[index].close
            entry_index = index
            continue

        peak_price = max(peak_price, bars[index].close)
        bars_held = index - entry_index
        should_exit, reason, exit_price = _exit_reason(
            bars[index],
            hist[index],
            hist[index - 1],
            entry_price=entry_price,
            peak_price=peak_price,
            bars_held=bars_held,
            ma7=ma7[index],
            target_pct=target_pct,
            intrabar_target_enabled=intrabar_target_enabled,
            stop_loss_pct=stop_loss_pct,
            trailing_activation_pct=trailing_activation_pct,
            trailing_giveback_pct=trailing_giveback_pct,
            breakeven_activation_pct=breakeven_activation_pct,
            breakeven_floor_pct=breakeven_floor_pct,
            momentum_exit_min_return_pct=momentum_exit_min_return_pct,
            exit_mode=exit_mode,
            max_hold_bars=max_hold_bars,
            runner_min_bars=runner_min_bars,
            runner_max_hold_bars=runner_max_hold_bars,
        )
        if should_exit:
            output.append(ShortQuickSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.SELL,
                price=exit_price or bars[index].close,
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
    breakout_lookback: int,
    min_volume_ratio: float,
    min_reclaim_pct: float,
    max_chase_pct: float,
    pullback_lookback: int,
    pullback_ma_pct: float,
    momentum_lookback: int,
    min_momentum_pct: float,
    max_momentum_pct: float,
    min_macd_hist_pct: float,
    allow_soft_trend: bool,
    retest_lookback: int,
    retest_tolerance_pct: float,
    secondary_start_enabled: bool,
    secondary_start_lookback: int,
    secondary_pullback_pct: float,
    secondary_min_rebound_pct: float,
    ignition_ok: bool,
    consolidation_bars: int,
    max_consolidation_range_pct: float,
    min_close_position: float,
    max_upper_shadow_pct: float,
    slope_bars: int,
    min_ma13_slope: float,
    min_ma34_slope: float,
) -> tuple[bool, float, str]:
    bar = bars[index]
    strict_trend = bar.close > ma7[index] > ma13[index] > ma34[index]  # type: ignore[operator]
    soft_trend = allow_soft_trend and bar.close > ma7[index] and bar.close > ma13[index] and ma13[index] >= ma34[index] * 0.992  # type: ignore[operator]
    trend_ok = strict_trend or soft_trend
    slope_ok = _slope_ok(ma13, index, slope_bars, min_ma13_slope) and _slope_ok(ma34, index, slope_bars, min_ma34_slope)
    compact = bar.close <= ma13[index] * (1 + max_chase_pct)  # type: ignore[operator]
    pullback_ok = _pullback_ok(bars, ma13, ma34, index, pullback_lookback, pullback_ma_pct)
    previous_high = max(item.high for item in bars[max(0, index - breakout_lookback):index])
    reclaim_pct = bar.close / previous_high - 1 if previous_high else 0.0
    retest_ok = _breakout_retest_ok(
        bars,
        index,
        breakout_lookback=breakout_lookback,
        retest_lookback=retest_lookback,
        retest_tolerance_pct=retest_tolerance_pct,
        min_reclaim_pct=min_reclaim_pct,
    )
    secondary_start_ok = _secondary_start_ok(
        bars,
        index,
        ma7,
        ma13,
        hist,
        enabled=secondary_start_enabled,
        lookback=secondary_start_lookback,
        pullback_pct=secondary_pullback_pct,
        min_rebound_pct=secondary_min_rebound_pct,
    )
    breakout_or_retest = reclaim_pct >= min_reclaim_pct or retest_ok or secondary_start_ok
    volume_ratio = bar.volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
    hist_pct = hist[index] / bar.close if bar.close else -1.0
    macd_ok = hist_pct >= min_macd_hist_pct and hist[index] > hist[index - 1] and hist[index] > min(hist[index - 3:index]) if index >= 3 else False
    momentum_ok = _momentum_ok(bars, index, momentum_lookback, min_momentum_pct, max_momentum_pct)
    close_position = (bar.close - bar.low) / (bar.high - bar.low) if bar.high > bar.low else 0.0
    strong_close = close_position >= min_close_position
    upper_shadow_pct = (bar.high - bar.close) / bar.close if bar.close else 1.0
    shadow_ok = upper_shadow_pct <= max_upper_shadow_pct
    consolidation_ok = _consolidation_ok(
        bars,
        index,
        consolidation_bars=consolidation_bars,
        max_range_pct=max_consolidation_range_pct,
    )
    score = _bounded(
        35
        + min(max((reclaim_pct - min_reclaim_pct) / 0.025, 0), 1) * 20
        + (12 if retest_ok else 0)
        + (14 if secondary_start_ok else 0)
        + (10 if ignition_ok else 0)
        + min(max((volume_ratio - min_volume_ratio) / 1.2, 0), 1) * 22
        + (10 if trend_ok else 0)
        + (8 if macd_ok else 0)
        + (8 if slope_ok else 0)
        + (8 if pullback_ok else 0)
        + (8 if momentum_ok else 0)
        + (5 if strong_close else 0)
        + (8 if consolidation_ok else 0)
        + (4 if shadow_ok else 0)
    )
    passed = (
        trend_ok
        and slope_ok
        and compact
        and pullback_ok
        and breakout_or_retest
        and ignition_ok
        and volume_ratio >= min_volume_ratio
        and macd_ok
        and momentum_ok
        and strong_close
        and shadow_ok
        and consolidation_ok
    )
    return passed, round(score, 1), _quality_label(score)


def _secondary_start_ok(
    bars: list[_Row],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    hist: list[float],
    *,
    enabled: bool,
    lookback: int,
    pullback_pct: float,
    min_rebound_pct: float,
) -> bool:
    if not enabled or lookback <= 3 or index < lookback + 1:
        return False
    current = bars[index]
    previous = bars[index - 1]
    window = bars[index - lookback:index]
    prior_high = max(row.high for row in window[:-1])
    pullback_low = min(row.low for row in window)
    if prior_high <= 0 or previous.close <= 0 or ma7[index] is None or ma13[index] is None:
        return False
    pulled_back = pullback_low <= prior_high * (1 - pullback_pct)
    reclaimed_short_ma = current.close >= ma7[index] and ma7[index] >= ma13[index]  # type: ignore[operator]
    rebound = current.close / previous.close - 1 >= min_rebound_pct
    macd_turns_up = hist[index] > hist[index - 1] and hist[index] > min(hist[max(0, index - 3):index])
    not_far_from_high = current.close >= prior_high * (1 - pullback_pct * 0.8)
    return pulled_back and reclaimed_short_ma and rebound and macd_turns_up and not_far_from_high


def _daily_ignition_ok(
    bars: list[_Row],
    index: int,
    *,
    lookback_sessions: int,
    min_return_pct: float,
    min_volume_ratio: float,
    max_bars_after: int,
) -> bool:
    if lookback_sessions <= 0:
        return True
    sessions = _session_summaries(bars[: index + 1])
    current_session = _session_key(bars[index].time)
    completed = [row for row in sessions if row["date"] != current_session]
    if len(completed) < lookback_sessions + 1:
        return False
    recent = completed[-lookback_sessions:]
    previous_sessions = completed[: -lookback_sessions]
    previous_volume_avg = sum(float(row["volume"]) for row in previous_sessions[-5:]) / max(min(len(previous_sessions), 5), 1)
    for session in recent:
        session_return = float(session["close"]) / float(session["open"]) - 1 if float(session["open"]) > 0 else 0.0
        volume_ratio = float(session["volume"]) / previous_volume_avg if previous_volume_avg > 0 else 0.0
        bars_after = sum(1 for row in bars[: index + 1] if _session_key(row.time) > str(session["date"]))
        if session_return >= min_return_pct and volume_ratio >= min_volume_ratio and (max_bars_after <= 0 or bars_after <= max_bars_after):
            return True
    return False


def _daily_ignition_flags(
    bars: list[_Row],
    *,
    lookback_sessions: int,
    min_return_pct: float,
    min_volume_ratio: float,
    max_bars_after: int,
) -> list[bool]:
    if lookback_sessions <= 0:
        return [True for _ in bars]
    sessions = _session_summaries(bars)
    session_index_by_date = {str(row["date"]): pos for pos, row in enumerate(sessions)}
    output: list[bool] = []
    for index, bar in enumerate(bars):
        current_session_index = session_index_by_date.get(_session_key(bar.time), -1)
        if current_session_index < lookback_sessions + 1:
            output.append(False)
            continue
        recent_start = current_session_index - lookback_sessions
        previous_sessions = sessions[:recent_start]
        previous_volume_avg = sum(float(row["volume"]) for row in previous_sessions[-5:]) / max(min(len(previous_sessions), 5), 1)
        passed = False
        for session in sessions[recent_start:current_session_index]:
            session_return = float(session["close"]) / float(session["open"]) - 1 if float(session["open"]) > 0 else 0.0
            volume_ratio = float(session["volume"]) / previous_volume_avg if previous_volume_avg > 0 else 0.0
            bars_after = index - int(session["end_index"])
            if session_return >= min_return_pct and volume_ratio >= min_volume_ratio and (max_bars_after <= 0 or bars_after <= max_bars_after):
                passed = True
                break
        output.append(passed)
    return output


def _session_summaries(bars: list[_Row]) -> list[dict[str, float | str]]:
    sessions: list[dict[str, float | str]] = []
    current_date = ""
    for index, bar in enumerate(bars):
        date = _session_key(bar.time)
        if date != current_date:
            sessions.append({"date": date, "open": bar.open, "high": bar.high, "low": bar.low, "close": bar.close, "volume": bar.volume, "end_index": float(index)})
            current_date = date
            continue
        sessions[-1]["high"] = max(float(sessions[-1]["high"]), bar.high)
        sessions[-1]["low"] = min(float(sessions[-1]["low"]), bar.low)
        sessions[-1]["close"] = bar.close
        sessions[-1]["volume"] = float(sessions[-1]["volume"]) + bar.volume
        sessions[-1]["end_index"] = float(index)
    return sessions


def _session_key(value: str) -> str:
    return value[:10]


def _breakout_retest_ok(
    bars: list[_Row],
    index: int,
    *,
    breakout_lookback: int,
    retest_lookback: int,
    retest_tolerance_pct: float,
    min_reclaim_pct: float,
) -> bool:
    if retest_lookback <= 0 or breakout_lookback <= 1:
        return False
    start = max(breakout_lookback, index - retest_lookback)
    current = bars[index]
    for breakout_index in range(start, index):
        prior_window = bars[max(0, breakout_index - breakout_lookback):breakout_index]
        if not prior_window:
            continue
        breakout_level = max(row.high for row in prior_window)
        if breakout_level <= 0:
            continue
        broke_out = bars[breakout_index].close >= breakout_level * (1 + min_reclaim_pct)
        retested = current.low <= breakout_level * (1 + retest_tolerance_pct)
        reclaimed = current.close >= breakout_level * (1 - retest_tolerance_pct * 0.5)
        if broke_out and retested and reclaimed:
            return True
    return False


def _momentum_ok(
    bars: list[_Row],
    index: int,
    lookback: int,
    min_momentum_pct: float,
    max_momentum_pct: float,
) -> bool:
    if lookback <= 0:
        return True
    previous_index = index - lookback
    if previous_index < 0 or bars[previous_index].close <= 0:
        return False
    momentum = bars[index].close / bars[previous_index].close - 1
    return min_momentum_pct <= momentum <= max_momentum_pct


def _pullback_ok(
    bars: list[_Row],
    ma13: list[float | None],
    ma34: list[float | None],
    index: int,
    lookback: int,
    tolerance_pct: float,
) -> bool:
    if lookback <= 0:
        return True
    start = max(0, index - lookback)
    for offset in range(start, index + 1):
        touched_ma13 = ma13[offset] is not None and bars[offset].low <= ma13[offset] * (1 + tolerance_pct)  # type: ignore[operator]
        touched_ma34 = ma34[offset] is not None and bars[offset].low <= ma34[offset] * (1 + tolerance_pct)  # type: ignore[operator]
        if touched_ma13 or touched_ma34:
            return True
    return False


def _slope_ok(values: list[float | None], index: int, slope_bars: int, min_slope: float) -> bool:
    if slope_bars <= 0:
        return True
    previous_index = index - slope_bars
    if previous_index < 0 or values[index] is None or values[previous_index] is None:
        return False
    previous = values[previous_index]
    current = values[index]
    if previous is None or current is None or previous <= 0:
        return False
    return current / previous - 1 >= min_slope


def _consolidation_ok(
    bars: list[_Row],
    index: int,
    *,
    consolidation_bars: int,
    max_range_pct: float,
) -> bool:
    if consolidation_bars <= 1:
        return True
    if index < consolidation_bars:
        return False
    window = bars[index - consolidation_bars:index]
    highest = max(row.high for row in window)
    lowest = min(row.low for row in window)
    midpoint = (highest + lowest) / 2
    if midpoint <= 0:
        return False
    return (highest - lowest) / midpoint <= max_range_pct


def _exit_reason(
    bar: _Row,
    hist: float,
    previous_hist: float,
    *,
    entry_price: float,
    peak_price: float,
    bars_held: int,
    ma7: float | None,
    target_pct: float,
    intrabar_target_enabled: bool,
    stop_loss_pct: float,
    trailing_activation_pct: float,
    trailing_giveback_pct: float,
    breakeven_activation_pct: float,
    breakeven_floor_pct: float,
    momentum_exit_min_return_pct: float,
    exit_mode: str,
    max_hold_bars: int,
    runner_min_bars: int,
    runner_max_hold_bars: int,
) -> tuple[bool, str, float | None]:
    if entry_price <= 0:
        return False, "", None
    target_price = entry_price * (1 + target_pct)
    if intrabar_target_enabled and bar.high >= target_price:
        return True, "short quick v1 intrabar take profit", target_price
    return_rate = bar.close / entry_price - 1
    if return_rate >= target_pct:
        return True, "short quick v1 take profit", None
    if return_rate <= -stop_loss_pct:
        return True, "short quick v1 protective stop", None
    if exit_mode == "target_stop_time":
        if bars_held >= max_hold_bars:
            return True, "short quick v1 time exit", None
        return False, "", None
    if exit_mode == "runner":
        runner_limit = runner_max_hold_bars if runner_max_hold_bars > 0 else max_hold_bars
        if breakeven_activation_pct > 0 and peak_price > entry_price * (1 + breakeven_activation_pct) and return_rate <= breakeven_floor_pct:
            return True, "short quick v1 runner breakeven floor exit", None
        if peak_price > entry_price * (1 + trailing_activation_pct) and bar.close < peak_price * (1 - trailing_giveback_pct):
            return True, "short quick v1 runner trailing giveback exit", None
        if bars_held >= runner_min_bars and ma7 is not None and return_rate >= momentum_exit_min_return_pct and bar.close < ma7 and hist < previous_hist:
            return True, "short quick v1 runner momentum exit", None
        if bars_held >= runner_limit:
            return True, "short quick v1 runner time exit", None
        return False, "", None
    if breakeven_activation_pct > 0 and peak_price > entry_price * (1 + breakeven_activation_pct) and return_rate <= breakeven_floor_pct:
        return True, "short quick v1 breakeven floor exit", None
    if peak_price > entry_price * (1 + trailing_activation_pct) and bar.close < peak_price * (1 - trailing_giveback_pct):
        return True, "short quick v1 trailing giveback exit", None
    if ma7 is not None and return_rate >= momentum_exit_min_return_pct and bar.close < ma7 and hist < previous_hist:
        return True, "short quick v1 momentum exit", None
    if bars_held >= max_hold_bars:
        return True, "short quick v1 time exit", None
    return False, "", None


def _quality_label(score: float) -> str:
    if score >= 76:
        return "超短强"
    if score >= 62:
        return "超短观察"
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
