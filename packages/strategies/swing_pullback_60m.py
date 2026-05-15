from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class SwingPullback60mSignal:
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


def swing_pullback_60m_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    volume_window: int = 20,
    daily_trend_mode: str = "strict",
    min_daily_momentum_pct: float = 0.04,
    min_volume_ratio: float = 1.0,
    min_ma77_ratio: float = 0.985,
    min_ma77_slope: float = -0.001,
    pullback_lookback: int = 6,
    pullback_ma_pct: float = 0.035,
    max_chase_pct: float = 0.055,
    min_macd_recover_bars: int = 2,
    macd_floor_pct: float = -0.006,
    min_close_position: float = 0.48,
    reversal_confirm_enabled: bool = False,
    reversal_volume_ratio: float = 1.15,
    reversal_close_above_prior_high_pct: float = 0.0,
    reclaim_entry_enabled: bool = False,
    reclaim_lookback: int = 4,
    reclaim_ma_pct: float = 0.018,
    reclaim_min_momentum_pct: float = 0.004,
    reclaim_volume_ratio: float = 1.0,
    target_pct: float = 0.08,
    stop_loss_pct: float = 0.035,
    trailing_activation_pct: float = 0.055,
    trailing_giveback_pct: float = 0.028,
    time_stop_bars: int = 10,
    min_profit_after_time_pct: float = 0.0,
    macd_exit_floor_pct: float = -0.008,
    max_hold_bars: int = 18,
) -> list[SwingPullback60mSignal]:
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    if len(bars) < 120:
        return []

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    ma77 = _sma(closes, 77)
    ma99 = _sma(closes, 99)
    volume_ma = _sma(volumes, volume_window)
    hist = _macd_hist(closes)
    daily_ok = _daily_trend_flags(bars, min_daily_momentum_pct, daily_trend_mode)

    output: list[SwingPullback60mSignal] = []
    in_position = False
    entry_price = 0.0
    entry_index = 0
    peak_price = 0.0

    for index in range(105, len(bars)):
        if not _has_values((index, index - 1, index - min_macd_recover_bars), ma7, ma13, ma34, ma77, ma99, volume_ma):
            continue
        if not in_position:
            passed, score, label = _entry_quality(
                bars,
                index,
                ma7,
                ma13,
                ma34,
                ma77,
                ma99,
                volume_ma,
                hist,
                daily_ok,
                min_volume_ratio,
                min_ma77_ratio,
                min_ma77_slope,
                pullback_lookback,
                pullback_ma_pct,
                max_chase_pct,
                min_macd_recover_bars,
                macd_floor_pct,
                min_close_position,
                reversal_confirm_enabled,
                reversal_volume_ratio,
                reversal_close_above_prior_high_pct,
                reclaim_entry_enabled,
                reclaim_lookback,
                reclaim_ma_pct,
                reclaim_min_momentum_pct,
                reclaim_volume_ratio,
            )
            if not passed:
                continue
            output.append(SwingPullback60mSignal(
                symbol=bars[index].symbol,
                time=bars[index].time,
                side=Side.BUY,
                price=bars[index].close,
                quantity=quantity,
                reason="60m swing pullback entry: daily trend plus 60m pullback and MACD recovery",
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
        should_exit, reason, price = _exit_reason(
            bars[index],
            entry_price=entry_price,
            peak_price=peak_price,
            bars_held=bars_held,
            target_pct=target_pct,
            stop_loss_pct=stop_loss_pct,
            trailing_activation_pct=trailing_activation_pct,
            trailing_giveback_pct=trailing_giveback_pct,
            time_stop_bars=time_stop_bars,
            min_profit_after_time_pct=min_profit_after_time_pct,
            macd_exit_floor_pct=macd_exit_floor_pct,
            max_hold_bars=max_hold_bars,
            ma13=ma13[index],
            hist=hist[index],
        )
        if should_exit:
            output.append(SwingPullback60mSignal(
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
    ma77: list[float | None],
    ma99: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
    daily_ok: list[bool],
    min_volume_ratio: float,
    min_ma77_ratio: float,
    min_ma77_slope: float,
    pullback_lookback: int,
    pullback_ma_pct: float,
    max_chase_pct: float,
    min_macd_recover_bars: int,
    macd_floor_pct: float,
    min_close_position: float,
    reversal_confirm_enabled: bool,
    reversal_volume_ratio: float,
    reversal_close_above_prior_high_pct: float,
    reclaim_entry_enabled: bool,
    reclaim_lookback: int,
    reclaim_ma_pct: float,
    reclaim_min_momentum_pct: float,
    reclaim_volume_ratio: float,
) -> tuple[bool, float, str]:
    bar = bars[index]
    trend_ok = bar.close > ma34[index] and ma77[index] >= ma99[index] * min_ma77_ratio and _slope_ok(ma77, index, 5, min_ma77_slope)  # type: ignore[operator]
    lookback = max(pullback_lookback, 1)
    pullback_ok = (
        min(b.low for b in bars[index - min(lookback, 4):index + 1]) <= ma34[index] * (1 + pullback_ma_pct)  # type: ignore[operator]
        or min(b.low for b in bars[index - lookback:index + 1]) <= ma77[index] * (1 + pullback_ma_pct)  # type: ignore[operator]
    )
    reclaim_ok = _reclaim_entry_confirmed(
        bars,
        index,
        ma13,
        ma34,
        volume_ma,
        reclaim_lookback,
        reclaim_ma_pct,
        reclaim_min_momentum_pct,
        reclaim_volume_ratio,
    ) if reclaim_entry_enabled else False
    not_chasing = bar.close <= ma13[index] * (1 + max_chase_pct)  # type: ignore[operator]
    volume_ratio = bar.volume / volume_ma[index] if volume_ma[index] else 0.0  # type: ignore[operator]
    volume_ok = volume_ratio >= min_volume_ratio
    recover_from = min(hist[index - min_macd_recover_bars:index])
    macd_ok = hist[index] > hist[index - 1] and hist[index] > recover_from and hist[index] > bar.close * macd_floor_pct
    close_position = (bar.close - bar.low) / (bar.high - bar.low) if bar.high > bar.low else 0.0
    close_ok = close_position >= min_close_position
    reversal_ok = _reversal_confirmed(
        bars,
        index,
        volume_ma,
        reversal_volume_ratio,
        reversal_close_above_prior_high_pct,
    ) if reversal_confirm_enabled else True
    score = _bounded(
        35
        + (20 if daily_ok[index] else 0)
        + (18 if trend_ok else 0)
        + min(max((volume_ratio - min_volume_ratio) / 1.0, 0), 1) * 12
        + min(max((hist[index] - recover_from) / max(bar.close * 0.01, 0.01), 0), 1) * 10
        + min(max(close_position - min_close_position, 0), 1) * 5
        + (8 if reversal_ok and reversal_confirm_enabled else 0)
        + (6 if reclaim_ok else 0)
    )
    passed = daily_ok[index] and trend_ok and (pullback_ok or reclaim_ok) and not_chasing and volume_ok and macd_ok and close_ok and reversal_ok
    return passed, round(score, 1), _quality_label(score)


def _reversal_confirmed(
    bars: list[_Row],
    index: int,
    volume_ma: list[float | None],
    min_volume_ratio: float,
    close_above_prior_high_pct: float,
) -> bool:
    if index <= 0 or volume_ma[index] in (None, 0):
        return False
    current = bars[index]
    previous = bars[index - 1]
    volume_ratio = current.volume / volume_ma[index]  # type: ignore[operator]
    bullish_body = current.close > current.open and current.close > previous.close
    body_reversal = current.close >= max(previous.open, previous.close)
    high_reclaim = current.close >= previous.high * (1 + close_above_prior_high_pct)
    return volume_ratio >= min_volume_ratio and bullish_body and (body_reversal or high_reclaim)


def _reclaim_entry_confirmed(
    bars: list[_Row],
    index: int,
    ma13: list[float | None],
    ma34: list[float | None],
    volume_ma: list[float | None],
    lookback: int,
    reclaim_ma_pct: float,
    min_momentum_pct: float,
    min_volume_ratio: float,
) -> bool:
    if index <= 0 or ma13[index] is None or ma34[index] is None or volume_ma[index] in (None, 0):
        return False
    previous_ma13 = ma13[index - 1]
    if previous_ma13 is None:
        return False
    start = max(0, index - max(lookback, 1))
    current = bars[index]
    previous = bars[index - 1]
    pullback_low = min(bar.low for bar in bars[start:index + 1])
    touched_fast_support = pullback_low <= ma13[index] * (1 + reclaim_ma_pct)  # type: ignore[operator]
    touched_mid_support = pullback_low <= ma34[index] * (1 + reclaim_ma_pct)  # type: ignore[operator]
    reclaimed_ma13 = previous.close < previous_ma13 and current.close > ma13[index]  # type: ignore[operator]
    reclaimed_range = current.close > max(bar.close for bar in bars[start:index])
    momentum_base = bars[start].close
    momentum = current.close / momentum_base - 1 if momentum_base else 0.0
    volume_ratio = current.volume / volume_ma[index]  # type: ignore[operator]
    bullish = current.close > current.open and current.close > previous.close
    return (
        (touched_fast_support or touched_mid_support)
        and (reclaimed_ma13 or reclaimed_range)
        and momentum >= min_momentum_pct
        and volume_ratio >= min_volume_ratio
        and bullish
        and current.close > ma34[index]  # type: ignore[operator]
    )


def _exit_reason(
    bar: _Row,
    *,
    entry_price: float,
    peak_price: float,
    bars_held: int,
    target_pct: float,
    stop_loss_pct: float,
    trailing_activation_pct: float,
    trailing_giveback_pct: float,
    time_stop_bars: int,
    min_profit_after_time_pct: float,
    macd_exit_floor_pct: float,
    max_hold_bars: int,
    ma13: float | None,
    hist: float,
) -> tuple[bool, str, float]:
    target_price = entry_price * (1 + target_pct)
    stop_price = entry_price * (1 - stop_loss_pct)
    if bar.high >= target_price:
        return True, f"60m target reached {target_pct:.1%}", target_price
    if bar.low <= stop_price:
        return True, f"60m stop loss {stop_loss_pct:.1%}", stop_price
    runup = peak_price / entry_price - 1 if entry_price else 0.0
    giveback = bar.close / peak_price - 1 if peak_price else 0.0
    if runup >= trailing_activation_pct and giveback <= -trailing_giveback_pct:
        return True, "60m trailing giveback", bar.close
    current_return = bar.close / entry_price - 1 if entry_price else 0.0
    if bars_held >= time_stop_bars and current_return < min_profit_after_time_pct:
        return True, "60m time stop without enough profit", bar.close
    if bars_held >= 4 and hist < bar.close * macd_exit_floor_pct and current_return < target_pct * 0.5:
        return True, "60m MACD weakened before target", bar.close
    if ma13 and bars_held >= 3 and bar.close < ma13 * 0.985:
        return True, "60m lost MA13 after rebound", bar.close
    if bars_held >= max_hold_bars:
        return True, "60m max hold exit", bar.close
    return False, "", bar.close


def _daily_trend_flags(bars: list[_Row], min_daily_momentum_pct: float, mode: str) -> list[bool]:
    sessions: list[tuple[str, float, float, float]] = []
    current = ""
    day_open = day_close = day_volume = 0.0
    for bar in bars:
        day = bar.time[:10]
        if day != current:
            if current:
                sessions.append((current, day_open, day_close, day_volume))
            current = day
            day_open = bar.open
            day_volume = 0.0
        day_close = bar.close
        day_volume += bar.volume
    if current:
        sessions.append((current, day_open, day_close, day_volume))
    day_index = {day: idx for idx, (day, _, _, _) in enumerate(sessions)}
    closes = [row[2] for row in sessions]
    volumes = [row[3] for row in sessions]
    ma20 = _sma(closes, 20)
    ma60 = _sma(closes, 60)
    volume_ma20 = _sma(volumes, 20)
    flags = []
    for bar in bars:
        idx = day_index.get(bar.time[:10], -1)
        if idx < 60 or not ma20[idx] or not ma60[idx] or not volume_ma20[idx]:
            flags.append(False)
            continue
        momentum = closes[idx] / closes[idx - 20] - 1 if closes[idx - 20] else 0.0
        day_return = closes[idx] / sessions[idx][1] - 1 if sessions[idx][1] else 0.0
        volume_ratio = volumes[idx] / volume_ma20[idx] if volume_ma20[idx] else 0.0
        if mode == "loose":
            trend_ok = closes[idx] > ma60[idx] and ma20[idx] >= ma60[idx] * 0.975
            momentum_ok = momentum >= min_daily_momentum_pct or (momentum > -0.015 and volume_ratio >= 1.15)
        elif mode == "price_above_ma60":
            trend_ok = closes[idx] > ma60[idx]
            momentum_ok = momentum >= min_daily_momentum_pct
        else:
            trend_ok = closes[idx] > ma20[idx] > ma60[idx]
            momentum_ok = momentum >= min_daily_momentum_pct
        flags.append(trend_ok and momentum_ok and (day_return > -0.04 or volume_ratio >= 1.15))
    return flags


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
