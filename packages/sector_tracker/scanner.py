from __future__ import annotations

from typing import Sequence


HISTORICAL_LEADER_LOOKBACK_BARS = 480
TRADING_DAYS_LOOKBACK = 10
INTRADAY_BARS_PER_DAY = {"5m": 48, "15m": 16, "30m": 8, "60m": 4, "day": 1, "week": 1}
CROSS_TREND_LOOKBACK_BARS = 20
CROSS_HOLD_CONFIRM_BARS = 2
NEAR_MA_THRESHOLD_PCT = 1.5
BOARD_NEAR_MA_MAX_THRESHOLD_PCT = 3.5
BOARD_NEAR_MA_ATR_MULTIPLIER = 0.5
BOARD_DIRECTION_BREADTH_PCT = 55.0
FIVE_MINUTE_RETEST_LOW_MIN_PCT = -0.5
FIVE_MINUTE_RETEST_LOW_MAX_PCT = 0.8
OPENING_GAP_MIN_PCT = -0.5
OPENING_GAP_MAX_PCT = 4.0
OPENING_CLOSE_POSITION_MIN_PCT = 70.0
OPENING_VOLUME_RATIO_MIN = 1.5


def atr_percent(bars: list[dict[str, object]], window: int = 14) -> float:
    if len(bars) < 2:
        return 0.0
    rows = bars[-(window + 1):]
    true_ranges: list[float] = []
    for index in range(1, len(rows)):
        high = float(rows[index]["high"])
        low = float(rows[index]["low"])
        previous_close = float(rows[index - 1]["close"])
        true_ranges.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
    latest_close = float(rows[-1]["close"])
    return (sum(true_ranges) / len(true_ranges) / latest_close * 100) if true_ranges and latest_close else 0.0


def adaptive_board_near_threshold_pct(bars: list[dict[str, object]]) -> float:
    threshold = NEAR_MA_THRESHOLD_PCT + BOARD_NEAR_MA_ATR_MULTIPLIER * atr_percent(bars)
    return round(min(BOARD_NEAR_MA_MAX_THRESHOLD_PCT, max(NEAR_MA_THRESHOLD_PCT, threshold)), 3)


def historical_leader_lookback_bars(period: str) -> int:
    return INTRADAY_BARS_PER_DAY.get(period, 48) * TRADING_DAYS_LOOKBACK


def moving_average(values: Sequence[float], window: int) -> list[float | None]:
    output: list[float | None] = []
    running = 0.0
    for index, value in enumerate(values):
        running += value
        if index >= window:
            running -= values[index - window]
        output.append(running / window if index + 1 >= window else None)
    return output


def scan_five_minute_entry_setups(
    bars: list[dict[str, object]],
    short_ma: int = 77,
    long_ma: int = 99,
) -> dict[str, dict[str, object] | None]:
    required = max(short_ma, long_ma) + 2
    if len(bars) < required:
        return {"retest": None, "opening_continuation": None}
    closes = [float(row["close"]) for row in bars]
    values = {
        short_ma: moving_average(closes, short_ma),
        long_ma: moving_average(closes, long_ma),
    }
    return {
        "retest": _latest_retest_setup(bars, closes, values),
        "opening_continuation": _latest_opening_continuation_setup(bars, closes, values),
    }


def _latest_retest_setup(
    bars: list[dict[str, object]],
    closes: list[float],
    values: dict[int, list[float | None]],
) -> dict[str, object] | None:
    confirm_index = len(bars) - 1
    touch_index = confirm_index - 1
    prior_index = touch_index - 1
    if prior_index < 0 or str(bars[touch_index]["trade_date"])[:10] != str(bars[confirm_index]["trade_date"])[:10]:
        return None
    if any(values[window][index] is None for window in values for index in (prior_index, touch_index, confirm_index)):
        return None
    prior_upper = max(float(values[window][prior_index]) for window in values)
    touch_upper = max(float(values[window][touch_index]) for window in values)
    confirm_upper = max(float(values[window][confirm_index]) for window in values)
    touch_low = float(bars[touch_index]["low"])
    distance_pct = (touch_low / touch_upper - 1) * 100 if touch_upper else 999.0
    if not (
        closes[prior_index] > prior_upper
        and FIVE_MINUTE_RETEST_LOW_MIN_PCT <= distance_pct <= FIVE_MINUTE_RETEST_LOW_MAX_PCT
        and closes[touch_index] > touch_upper
        and closes[confirm_index] > confirm_upper
        and closes[confirm_index] > float(bars[touch_index]["high"])
    ):
        return None
    target_window = max(values, key=lambda window: float(values[window][touch_index] or 0))
    return {
        "variant": "leader_retest_5m",
        "touch_at": bars[touch_index]["trade_date"],
        "confirmed_at": bars[confirm_index]["trade_date"],
        "price": round(closes[confirm_index], 4),
        "ma_window": target_window,
        "ma_value": round(float(values[target_window][confirm_index] or 0), 4),
        "distance_pct": round(distance_pct, 3),
        "quality_points": round(max(0.0, 15.0 * (1 - abs(distance_pct) / 1.5)), 1),
    }


def _latest_opening_continuation_setup(
    bars: list[dict[str, object]],
    closes: list[float],
    values: dict[int, list[float | None]],
) -> dict[str, object] | None:
    latest_index = len(bars) - 1
    trade_date = str(bars[latest_index]["trade_date"])[:10]
    day_indices = [index for index, row in enumerate(bars) if str(row["trade_date"])[:10] == trade_date]
    if len(day_indices) < 2:
        return None
    first_index = day_indices[0]
    latest_clock = str(bars[latest_index]["trade_date"])[11:16]
    if latest_clock < "09:40" or latest_clock > "10:00" or first_index == 0:
        return None
    if any(values[window][index] is None for window in values for index in (first_index, latest_index)):
        return None
    first = bars[first_index]
    previous_close = closes[first_index - 1]
    gap_pct = (float(first["open"]) / previous_close - 1) * 100 if previous_close else 999.0
    first_range = float(first["high"]) - float(first["low"])
    close_position_pct = (
        (float(first["close"]) - float(first["low"])) / first_range * 100
        if first_range > 0
        else 50.0
    )
    first_volume_ratio = _opening_volume_ratio(bars, first_index)
    first_upper = max(float(values[window][first_index]) for window in values)
    latest_upper = max(float(values[window][latest_index]) for window in values)
    first_break_index = next(
        (
            index
            for index in day_indices[1:]
            if str(bars[index]["trade_date"])[11:16] <= "10:00"
            and closes[index] > float(first["high"])
            and closes[index] > max(float(values[window][index] or 0) for window in values)
        ),
        None,
    )
    if not (
        OPENING_GAP_MIN_PCT <= gap_pct <= OPENING_GAP_MAX_PCT
        and float(first["close"]) > float(first["open"])
        and close_position_pct >= OPENING_CLOSE_POSITION_MIN_PCT
        and first_volume_ratio >= OPENING_VOLUME_RATIO_MIN
        and float(first["close"]) > first_upper
        and closes[latest_index] > latest_upper
        and first_break_index == latest_index
    ):
        return None
    target_window = max(values, key=lambda window: float(values[window][latest_index] or 0))
    quality_points = min(
        15.0,
        7.5
        + min(4.0, max(0.0, first_volume_ratio - OPENING_VOLUME_RATIO_MIN) * 2)
        + min(3.5, max(0.0, close_position_pct - OPENING_CLOSE_POSITION_MIN_PCT) / 10),
    )
    return {
        "variant": "opening_continuation_5m",
        "opening_at": first["trade_date"],
        "confirmed_at": bars[latest_index]["trade_date"],
        "price": round(closes[latest_index], 4),
        "ma_window": target_window,
        "ma_value": round(float(values[target_window][latest_index] or 0), 4),
        "distance_pct": round((closes[latest_index] / latest_upper - 1) * 100, 3),
        "gap_pct": round(gap_pct, 3),
        "opening_close_position_pct": round(close_position_pct, 1),
        "opening_volume_ratio": round(first_volume_ratio, 2),
        "quality_points": round(quality_points, 1),
    }


def _opening_volume_ratio(bars: list[dict[str, object]], first_index: int) -> float:
    first_by_date: dict[str, float] = {}
    for row in bars[:first_index]:
        trade_date = str(row["trade_date"])[:10]
        if trade_date not in first_by_date:
            first_by_date[trade_date] = float(row.get("volume") or 0)
    history = [value for value in list(first_by_date.values())[-10:] if value > 0]
    average = sum(history) / len(history) if history else 0.0
    return float(bars[first_index].get("volume") or 0) / average if average else 0.0


def _empty_ma_crosses(short_ma: int, long_ma: int) -> dict[str, dict[str, object]]:
    return {
        str(window): {
            "window": window,
            "last_breakout_at": None,
            "last_breakout_price": None,
            "last_breakout_confirmed": False,
            "last_breakout_confirmation": None,
            "breakout_confirmation_now": False,
            "last_breakout_confirmation_at": None,
            "last_breakout_confirmation_price": None,
            "last_confirmed_breakout_at": None,
            "last_confirmed_breakout_price": None,
            "last_confirmed_breakout_confirmation": None,
            "breakout_now": False,
            "recent_breakouts": [],
            "last_breakdown_at": None,
            "last_breakdown_price": None,
            "last_breakdown_confirmed": False,
            "last_breakdown_confirmation": None,
            "breakdown_confirmation_now": False,
            "last_breakdown_confirmation_at": None,
            "last_breakdown_confirmation_price": None,
            "last_confirmed_breakdown_at": None,
            "last_confirmed_breakdown_price": None,
            "last_confirmed_breakdown_confirmation": None,
            "breakdown_now": False,
            "recent_breakdowns": [],
            "current_ma": None,
            "distance_pct": None,
            "near_now": False,
            "approaching_now": False,
            "approach_direction": None,
        }
        for window in {short_ma, long_ma}
    }


def _ma_cross_summary(
    bars: list[dict[str, object]],
    closes: list[float],
    values: list[float | None],
    window: int,
    completed_bars: int,
) -> dict[str, object]:
    breakout_indices: list[int] = []
    breakdown_indices: list[int] = []
    for index in range(1, len(closes)):
        current = values[index]
        previous = values[index - 1]
        if current is None or previous is None:
            continue
        if closes[index - 1] <= float(previous) and closes[index] > float(current):
            breakout_indices.append(index)
        if closes[index - 1] >= float(previous) and closes[index] < float(current):
            breakdown_indices.append(index)
    last_breakout_index = breakout_indices[-1] if breakout_indices else None
    last_breakdown_index = breakdown_indices[-1] if breakdown_indices else None
    breakout_states = {index: _cross_confirmation(closes, [values], index, "breakout", completed_bars) for index in breakout_indices}
    breakdown_states = {index: _cross_confirmation(closes, [values], index, "breakdown", completed_bars) for index in breakdown_indices}
    confirmed_breakout_indices = [index for index in breakout_indices if breakout_states[index] in {"trend", "rebound"}]
    confirmed_breakdown_indices = [index for index in breakdown_indices if breakdown_states[index] in {"trend", "pullback"}]
    last_confirmed_breakout_index = confirmed_breakout_indices[-1] if confirmed_breakout_indices else None
    last_confirmed_breakdown_index = confirmed_breakdown_indices[-1] if confirmed_breakdown_indices else None
    latest_value = values[-1]
    previous_value = values[-2]
    distance_pct = (closes[-1] / float(latest_value) - 1) * 100 if latest_value else None
    previous_distance_pct = (closes[-2] / float(previous_value) - 1) * 100 if previous_value else None
    near_now = distance_pct is not None and abs(distance_pct) <= NEAR_MA_THRESHOLD_PCT
    approach_direction = "breakout" if distance_pct is not None and distance_pct < 0 else "breakdown" if distance_pct is not None and distance_pct > 0 else None
    last_breakout_confirmation = breakout_states.get(last_breakout_index) if last_breakout_index is not None else None
    last_breakdown_confirmation = breakdown_states.get(last_breakdown_index) if last_breakdown_index is not None else None
    last_breakout_confirmed = last_breakout_confirmation in {"trend", "rebound"}
    last_breakdown_confirmed = last_breakdown_confirmation in {"trend", "pullback"}
    approaching_now = bool(
        near_now
        and approach_direction is not None
        and previous_distance_pct is not None
        and abs(distance_pct) < abs(previous_distance_pct)
        and (
            (approach_direction == "breakout" and closes[-1] > closes[-2])
            or (approach_direction == "breakdown" and closes[-1] < closes[-2])
        )
    )
    return {
        "window": window,
        "last_breakout_at": bars[last_breakout_index]["trade_date"] if last_breakout_index is not None else None,
        "last_breakout_price": round(closes[last_breakout_index], 4) if last_breakout_index is not None else None,
        "last_breakout_confirmed": last_breakout_confirmed,
        "last_breakout_confirmation": last_breakout_confirmation,
        "breakout_confirmation_now": bool(last_breakout_index is not None and last_breakout_confirmation == "rebound" and last_breakout_index + CROSS_HOLD_CONFIRM_BARS - 1 == completed_bars - 1),
        "last_breakout_confirmation_at": bars[last_breakout_index + 1]["trade_date"] if last_breakout_index is not None and last_breakout_confirmation == "rebound" else None,
        "last_breakout_confirmation_price": round(closes[last_breakout_index + 1], 4) if last_breakout_index is not None and last_breakout_confirmation == "rebound" else None,
        "last_confirmed_breakout_at": bars[last_confirmed_breakout_index]["trade_date"] if last_confirmed_breakout_index is not None else None,
        "last_confirmed_breakout_price": round(closes[last_confirmed_breakout_index], 4) if last_confirmed_breakout_index is not None else None,
        "last_confirmed_breakout_confirmation": breakout_states.get(last_confirmed_breakout_index) if last_confirmed_breakout_index is not None else None,
        "breakout_now": last_breakout_index == len(bars) - 1,
        "recent_breakouts": [
            {
                "at": bars[index]["trade_date"],
                "price": round(closes[index], 4),
                "confirmed": breakout_states[index] in {"trend", "rebound"},
                "confirmation": breakout_states[index],
            }
            for index in reversed(breakout_indices[-2:])
        ],
        "last_breakdown_at": bars[last_breakdown_index]["trade_date"] if last_breakdown_index is not None else None,
        "last_breakdown_price": round(closes[last_breakdown_index], 4) if last_breakdown_index is not None else None,
        "last_breakdown_confirmed": last_breakdown_confirmed,
        "last_breakdown_confirmation": last_breakdown_confirmation,
        "breakdown_confirmation_now": bool(last_breakdown_index is not None and last_breakdown_confirmation == "pullback" and last_breakdown_index + CROSS_HOLD_CONFIRM_BARS - 1 == completed_bars - 1),
        "last_breakdown_confirmation_at": bars[last_breakdown_index + 1]["trade_date"] if last_breakdown_index is not None and last_breakdown_confirmation == "pullback" else None,
        "last_breakdown_confirmation_price": round(closes[last_breakdown_index + 1], 4) if last_breakdown_index is not None and last_breakdown_confirmation == "pullback" else None,
        "last_confirmed_breakdown_at": bars[last_confirmed_breakdown_index]["trade_date"] if last_confirmed_breakdown_index is not None else None,
        "last_confirmed_breakdown_price": round(closes[last_confirmed_breakdown_index], 4) if last_confirmed_breakdown_index is not None else None,
        "last_confirmed_breakdown_confirmation": breakdown_states.get(last_confirmed_breakdown_index) if last_confirmed_breakdown_index is not None else None,
        "breakdown_now": last_breakdown_index == len(bars) - 1,
        "recent_breakdowns": [
            {
                "at": bars[index]["trade_date"],
                "price": round(closes[index], 4),
                "confirmed": breakdown_states[index] in {"trend", "pullback"},
                "confirmation": breakdown_states[index],
            }
            for index in reversed(breakdown_indices[-2:])
        ],
        "current_ma": round(float(latest_value), 4) if latest_value is not None else None,
        "distance_pct": round(distance_pct, 3) if distance_pct is not None else None,
        "near_now": near_now,
        "approaching_now": approaching_now,
        "approach_direction": approach_direction,
    }


def _crossed_ma_windows(
    index: int | None,
    closes: list[float],
    values_by_window: dict[int, list[float | None]],
    direction: str,
) -> list[int]:
    if index is None:
        return []
    crossed: list[int] = []
    for window, values in values_by_window.items():
        current = values[index]
        previous = values[index - 1]
        if current is None or previous is None:
            continue
        if direction == "breakout" and closes[index - 1] <= float(previous) and closes[index] > float(current):
            crossed.append(window)
        if direction == "breakdown" and closes[index - 1] >= float(previous) and closes[index] < float(current):
            crossed.append(window)
    return sorted(crossed)


def scan_sector(
    bars: list[dict[str, object]],
    short_ma: int = 77,
    long_ma: int = 99,
    completed_bars: int | None = None,
) -> dict[str, object]:
    required = max(short_ma, long_ma) + 1
    if len(bars) < required:
        return {
            "status": "missing",
            "ready": False,
            "bars": len(bars),
            "required_bars": required,
            "signal_now": False,
            "breakdown_now": False,
            "last_breakout_at": None,
            "last_breakout_price": None,
            "last_breakout_confirmed": False,
            "last_breakout_confirmation": None,
            "last_confirmed_breakout_at": None,
            "last_confirmed_breakout_price": None,
            "last_breakdown_at": None,
            "last_breakdown_price": None,
            "last_breakdown_confirmed": False,
            "last_breakdown_confirmation": None,
            "last_confirmed_breakdown_at": None,
            "last_confirmed_breakdown_price": None,
            "last_cross_direction": None,
            "last_cross_at": None,
            "last_cross_price": None,
            "last_breakout_mas": [],
            "last_breakdown_mas": [],
            "ma_crosses": _empty_ma_crosses(short_ma, long_ma),
            "ma_state": "missing",
        }

    closes = [float(row["close"]) for row in bars]
    confirmation_bars = min(len(bars), completed_bars if completed_bars is not None else len(bars))
    short_values = moving_average(closes, short_ma)
    long_values = moving_average(closes, long_ma)
    breakout_indices = _breakout_indices(closes, short_values, long_values)
    breakdown_indices = _breakdown_indices(closes, short_values, long_values)
    dual_values = [short_values, long_values]
    breakout_states = {index: _cross_confirmation(closes, dual_values, index, "breakout", confirmation_bars) for index in breakout_indices}
    breakdown_states = {index: _cross_confirmation(closes, dual_values, index, "breakdown", confirmation_bars) for index in breakdown_indices}
    confirmed_breakout_indices = [index for index in breakout_indices if breakout_states[index] in {"trend", "rebound"}]
    confirmed_breakdown_indices = [index for index in breakdown_indices if breakdown_states[index] in {"trend", "pullback"}]
    ma_crosses = {
        str(short_ma): _ma_cross_summary(bars, closes, short_values, short_ma, confirmation_bars),
        str(long_ma): _ma_cross_summary(bars, closes, long_values, long_ma, confirmation_bars),
    }
    latest_index = len(bars) - 1
    latest_short = float(short_values[latest_index] or 0)
    latest_long = float(long_values[latest_index] or 0)
    previous_short = float(short_values[latest_index - 1] or latest_short)
    previous_long = float(long_values[latest_index - 1] or latest_long)
    latest_close = closes[latest_index]
    previous_close = closes[latest_index - 1]
    upper_threshold = max(latest_short, latest_long)
    lower_threshold = min(latest_short, latest_long)
    distance_pct = (latest_close / upper_threshold - 1) * 100 if upper_threshold else 0.0
    down_distance_pct = (latest_close / lower_threshold - 1) * 100 if lower_threshold else 0.0
    bar_change_pct = (latest_close / previous_close - 1) * 100 if previous_close else 0.0
    short_ma_slope_pct = (latest_short / previous_short - 1) * 100 if previous_short else 0.0
    long_ma_slope_pct = (latest_long / previous_long - 1) * 100 if previous_long else 0.0
    if bar_change_pct > 0 and short_ma_slope_pct >= 0 and long_ma_slope_pct >= 0:
        trend_direction = "up"
    elif bar_change_pct < 0 and short_ma_slope_pct <= 0 and long_ma_slope_pct <= 0:
        trend_direction = "down"
    else:
        trend_direction = "mixed"
    signal_now = bool(breakout_indices and breakout_indices[-1] == latest_index)
    breakdown_now = bool(breakdown_indices and breakdown_indices[-1] == latest_index)
    if latest_close > latest_short and latest_close > latest_long:
        ma_state = "above_both"
    elif latest_close < latest_short and latest_close < latest_long:
        ma_state = "below_both"
    else:
        ma_state = "mixed"
    if signal_now and breakout_states.get(latest_index) in {"trend", "rebound"}:
        status = "breakout"
    elif breakdown_now and breakdown_states.get(latest_index) in {"trend", "pullback"}:
        status = "breakdown"
    elif latest_close > latest_short and latest_close > latest_long:
        status = "above"
    elif distance_pct >= -1:
        status = "near"
    else:
        status = "below"

    last_index = breakout_indices[-1] if breakout_indices else None
    last_breakdown_index = breakdown_indices[-1] if breakdown_indices else None
    last_confirmed_breakout_index = confirmed_breakout_indices[-1] if confirmed_breakout_indices else None
    last_confirmed_breakdown_index = confirmed_breakdown_indices[-1] if confirmed_breakdown_indices else None
    last_breakout_confirmation = breakout_states.get(last_index) if last_index is not None else None
    last_breakdown_confirmation = breakdown_states.get(last_breakdown_index) if last_breakdown_index is not None else None
    last_breakout_confirmed = last_breakout_confirmation in {"trend", "rebound"}
    last_breakdown_confirmed = last_breakdown_confirmation in {"trend", "pullback"}
    values_by_window = {short_ma: short_values, long_ma: long_values}
    last_breakout_mas = _crossed_ma_windows(last_index, closes, values_by_window, "breakout")
    last_breakdown_mas = _crossed_ma_windows(last_breakdown_index, closes, values_by_window, "breakdown")
    cross_candidates = [
        (last_index, "breakout"),
        (last_breakdown_index, "breakdown"),
    ]
    last_cross_index, last_cross_direction = max(
        ((index, direction) for index, direction in cross_candidates if index is not None),
        default=(None, None),
        key=lambda row: int(row[0]),
    )
    return {
        "status": status,
        "ready": True,
        "bars": len(bars),
        "required_bars": required,
        "signal_now": signal_now,
        "breakdown_now": breakdown_now,
        "last_breakout_at": bars[last_index]["trade_date"] if last_index is not None else None,
        "last_breakout_price": round(closes[last_index], 4) if last_index is not None else None,
        "last_breakout_confirmed": last_breakout_confirmed,
        "last_breakout_confirmation": last_breakout_confirmation,
        "last_confirmed_breakout_at": bars[last_confirmed_breakout_index]["trade_date"] if last_confirmed_breakout_index is not None else None,
        "last_confirmed_breakout_price": round(closes[last_confirmed_breakout_index], 4) if last_confirmed_breakout_index is not None else None,
        "bars_since_confirmed_breakout": latest_index - last_confirmed_breakout_index if last_confirmed_breakout_index is not None else None,
        "bars_since_breakout": latest_index - last_index if last_index is not None else None,
        "last_breakdown_at": bars[last_breakdown_index]["trade_date"] if last_breakdown_index is not None else None,
        "last_breakdown_price": round(closes[last_breakdown_index], 4) if last_breakdown_index is not None else None,
        "last_breakdown_confirmed": last_breakdown_confirmed,
        "last_breakdown_confirmation": last_breakdown_confirmation,
        "last_confirmed_breakdown_at": bars[last_confirmed_breakdown_index]["trade_date"] if last_confirmed_breakdown_index is not None else None,
        "last_confirmed_breakdown_price": round(closes[last_confirmed_breakdown_index], 4) if last_confirmed_breakdown_index is not None else None,
        "bars_since_confirmed_breakdown": latest_index - last_confirmed_breakdown_index if last_confirmed_breakdown_index is not None else None,
        "bars_since_breakdown": latest_index - last_breakdown_index if last_breakdown_index is not None else None,
        "last_cross_direction": last_cross_direction,
        "last_cross_at": bars[last_cross_index]["trade_date"] if last_cross_index is not None else None,
        "last_cross_price": round(closes[last_cross_index], 4) if last_cross_index is not None else None,
        "last_breakout_mas": last_breakout_mas,
        "last_breakdown_mas": last_breakdown_mas,
        "ma_crosses": ma_crosses,
        "ma_state": ma_state,
        "latest_at": bars[-1]["trade_date"],
        "latest_close": round(latest_close, 4),
        "short_ma": round(latest_short, 4),
        "long_ma": round(latest_long, 4),
        "distance_pct": round(distance_pct, 3),
        "up_distance_pct": round(distance_pct, 3),
        "down_distance_pct": round(down_distance_pct, 3),
        "bar_change_pct": round(bar_change_pct, 3),
        "short_ma_slope_pct": round(short_ma_slope_pct, 4),
        "long_ma_slope_pct": round(long_ma_slope_pct, 4),
        "trend_direction": trend_direction,
    }


def scan_leading_members(
    board_bars: list[dict[str, object]],
    members: list[dict[str, object]],
    member_bars: dict[str, list[dict[str, object]]],
    short_ma: int = 77,
    long_ma: int = 99,
    leader_lookback_bars: int = HISTORICAL_LEADER_LOOKBACK_BARS,
) -> dict[str, object]:
    board_scan = scan_sector(board_bars, short_ma=short_ma, long_ma=long_ma)
    board_return = _window_return(board_bars, 12)
    board_breakout_at = str(board_scan.get("last_confirmed_breakout_at") or "")
    board_breakout_index = _time_index(board_bars, board_breakout_at)
    history_start_at = (
        str(board_bars[max(0, board_breakout_index - leader_lookback_bars)]["trade_date"])
        if board_breakout_index is not None
        else ""
    )
    board_return_since_breakout = _return_from_time(board_bars, board_breakout_at)
    enriched: list[dict[str, object]] = []
    leaders: list[dict[str, object]] = []
    historical_leaders: list[dict[str, object]] = []
    for member in members:
        symbol = str(member.get("symbol") or "")
        bars = member_bars.get(symbol, [])
        stock_scan = scan_sector(bars, short_ma=short_ma, long_ma=long_ma)
        stock_return = _window_return(bars, 12)
        volume_ratio = _volume_ratio(bars, 20)
        relative_strength = stock_return - board_return
        recent_breakout = (
            stock_scan.get("status") in {"breakout", "above"}
            and stock_scan.get("bars_since_confirmed_breakout") is not None
            and int(stock_scan["bars_since_confirmed_breakout"]) <= 12
        )
        is_leader = bool(recent_breakout and volume_ratio >= 1.5 and relative_strength >= 0.5)
        score = max(0.0, relative_strength) * 12 + min(volume_ratio, 4.0) * 15 + (20 if recent_breakout else 0)
        stock_breakout_index = _historical_stock_breakout_index(
            bars,
            short_ma,
            long_ma,
            history_start_at,
            board_breakout_at,
        )
        stock_breakout_at = str(bars[stock_breakout_index]["trade_date"]) if stock_breakout_index is not None else None
        lead_bars = _lead_bar_count(board_bars, stock_breakout_at, board_breakout_at)
        stock_return_since_board = _return_from_time(bars, board_breakout_at)
        excess_return = stock_return_since_board - board_return_since_breakout
        historical_leader = bool(stock_breakout_index is not None and lead_bars > 0 and excess_return > 0)
        breakout_volume_ratio = _volume_ratio_at(bars, stock_breakout_index, 20) if stock_breakout_index is not None else 0.0
        historical_score = max(excess_return, 0) * 15 + lead_bars + min(breakout_volume_ratio, 4.0) * 5
        ma_distances = [
            float(level["distance_pct"])
            for level in (stock_scan.get("ma_crosses") or {}).values()
            if level.get("distance_pct") is not None
        ]
        closest_ma_distance = min(ma_distances, key=abs, default=None)
        strength_score = _member_strength_score(
            stock_scan,
            relative_strength=relative_strength,
            volume_ratio=volume_ratio,
            closest_ma_distance=abs(closest_ma_distance) if closest_ma_distance is not None else None,
        )
        row = {
            **member,
            "bars": len(bars),
            "status": stock_scan.get("status", "missing"),
            "signal_now": stock_scan.get("signal_now", False),
            "last_breakout_at": stock_scan.get("last_breakout_at"),
            "last_breakout_price": stock_scan.get("last_breakout_price"),
            "last_breakout_confirmed": stock_scan.get("last_breakout_confirmed", False),
            "last_confirmed_breakout_at": stock_scan.get("last_confirmed_breakout_at"),
            "last_confirmed_breakout_price": stock_scan.get("last_confirmed_breakout_price"),
            "last_breakout_mas": stock_scan.get("last_breakout_mas", []),
            "bars_since_breakout": stock_scan.get("bars_since_breakout"),
            "breakdown_now": stock_scan.get("breakdown_now", False),
            "last_breakdown_at": stock_scan.get("last_breakdown_at"),
            "last_breakdown_price": stock_scan.get("last_breakdown_price"),
            "last_breakdown_confirmed": stock_scan.get("last_breakdown_confirmed", False),
            "last_confirmed_breakdown_at": stock_scan.get("last_confirmed_breakdown_at"),
            "last_confirmed_breakdown_price": stock_scan.get("last_confirmed_breakdown_price"),
            "last_breakdown_mas": stock_scan.get("last_breakdown_mas", []),
            "bars_since_breakdown": stock_scan.get("bars_since_breakdown"),
            "last_cross_direction": stock_scan.get("last_cross_direction"),
            "last_cross_at": stock_scan.get("last_cross_at"),
            "last_cross_price": stock_scan.get("last_cross_price"),
            "ma_crosses": stock_scan.get("ma_crosses", {}),
            "ma_state": stock_scan.get("ma_state", "missing"),
            "latest_close": stock_scan.get("latest_close"),
            "short_ma": stock_scan.get("short_ma"),
            "long_ma": stock_scan.get("long_ma"),
            "distance_pct": stock_scan.get("distance_pct"),
            "volume_ratio": round(volume_ratio, 2),
            "relative_strength_pct": round(relative_strength, 2),
            "is_leading": is_leader,
            "lead_score": round(score, 2),
            "is_historical_leader": historical_leader,
            "stock_breakout_at": stock_breakout_at,
            "stock_breakout_price": round(float(bars[stock_breakout_index]["close"]), 4) if stock_breakout_index is not None else None,
            "board_breakout_at": board_breakout_at or None,
            "lead_bars": lead_bars,
            "breakout_volume_ratio": round(breakout_volume_ratio, 2),
            "return_since_board_breakout_pct": round(stock_return_since_board, 2),
            "board_return_since_breakout_pct": round(board_return_since_breakout, 2),
            "excess_return_pct": round(excess_return, 2),
            "historical_score": round(historical_score, 2),
            "closest_ma_distance_pct": round(closest_ma_distance, 3) if closest_ma_distance is not None else None,
            "strength_score": strength_score,
        }
        enriched.append(row)
        if is_leader:
            leaders.append(row)
        if historical_leader:
            historical_leaders.append(row)

    leaders.sort(key=lambda row: float(row["lead_score"]), reverse=True)
    historical_leaders.sort(
        key=lambda row: (float(row["excess_return_pct"]), int(row["lead_bars"])),
        reverse=True,
    )
    strength_order = sorted(
        (row for row in enriched if int(row.get("bars") or 0) >= max(short_ma, long_ma) + 1),
        key=lambda row: (-float(row.get("strength_score") or 0), str(row.get("name") or row.get("symbol") or "")),
    )
    strength_rank_by_symbol = {str(row.get("symbol")): index for index, row in enumerate(strength_order, start=1)}
    enriched.sort(
        key=lambda row: (
            int(row.get("bars") or 0) < max(short_ma, long_ma) + 1,
            -float(row.get("closest_ma_distance_pct")) if row.get("closest_ma_distance_pct") is not None else 999.0,
            -float(row.get("strength_score") or 0),
            str(row.get("name") or row.get("symbol") or ""),
        )
    )
    rank = 0
    for row in enriched:
        if int(row.get("bars") or 0) < max(short_ma, long_ma) + 1:
            row["strength_rank"] = None
            row["ma_rank"] = None
            continue
        rank += 1
        row["strength_rank"] = strength_rank_by_symbol.get(str(row.get("symbol")))
        row["ma_rank"] = rank
    board_waiting = board_scan.get("status") in {"near", "below"}
    board_near = float(board_scan.get("distance_pct") or -999) >= -2.0
    return {
        "prestart": bool(board_waiting and board_near and len(leaders) >= 2),
        "leading_count": len(leaders),
        "historical_leading_count": len(historical_leaders),
        "leader_lookback_bars": leader_lookback_bars,
        "board_status": board_scan.get("status"),
        "board_breakout_at": board_breakout_at or None,
        "board_breakout_price": board_scan.get("last_confirmed_breakout_price"),
        "board_breakdown_at": board_scan.get("last_confirmed_breakdown_at"),
        "board_breakdown_price": board_scan.get("last_confirmed_breakdown_price"),
        "board_return_since_breakout_pct": round(board_return_since_breakout, 2),
        "scanned_members": sum(1 for row in enriched if int(row.get("bars") or 0) >= max(short_ma, long_ma) + 1),
        "leaders": leaders,
        "historical_leaders": historical_leaders,
        "members": enriched,
    }


def _member_strength_score(
    scan: dict[str, object],
    *,
    relative_strength: float,
    volume_ratio: float,
    closest_ma_distance: float | None,
) -> float:
    momentum = 50.0
    momentum += float(scan.get("bar_change_pct") or 0) * 10
    momentum += float(scan.get("short_ma_slope_pct") or 0) * 50
    momentum += float(scan.get("long_ma_slope_pct") or 0) * 50
    trend = str(scan.get("trend_direction") or "mixed")
    momentum += 12 if trend == "up" else -12 if trend == "down" else 0
    momentum = min(100.0, max(0.0, momentum))
    relative = min(100.0, max(0.0, 50 + relative_strength * 10))
    volume = min(100.0, max(0.0, volume_ratio / 3 * 100))
    proximity = 0.0 if closest_ma_distance is None else max(0.0, 1 - closest_ma_distance / 3.5) * 100
    score = momentum * 0.4 + relative * 0.25 + volume * 0.2 + proximity * 0.15
    if scan.get("signal_now"):
        score += 8
    if scan.get("breakdown_now"):
        score -= 8
    return round(min(100.0, max(0.0, score)), 1)


def _window_return(bars: list[dict[str, object]], window: int) -> float:
    if len(bars) <= window:
        return 0.0
    start = float(bars[-window - 1]["close"])
    end = float(bars[-1]["close"])
    return (end / start - 1) * 100 if start else 0.0


def _volume_ratio(bars: list[dict[str, object]], window: int) -> float:
    if len(bars) <= window:
        return 0.0
    previous = [float(row.get("volume") or 0) for row in bars[-window - 1 : -1]]
    average = sum(previous) / len(previous) if previous else 0.0
    return float(bars[-1].get("volume") or 0) / average if average else 0.0


def _volume_ratio_at(bars: list[dict[str, object]], index: int, window: int) -> float:
    if index < window:
        return 0.0
    previous = [float(row.get("volume") or 0) for row in bars[index - window : index]]
    average = sum(previous) / len(previous) if previous else 0.0
    return float(bars[index].get("volume") or 0) / average if average else 0.0


def _return_from_time(bars: list[dict[str, object]], start_at: str) -> float:
    if not bars or not start_at:
        return 0.0
    candidates = [row for row in bars if str(row["trade_date"]) <= start_at]
    if not candidates:
        return 0.0
    start = float(candidates[-1]["close"])
    end = float(bars[-1]["close"])
    return (end / start - 1) * 100 if start else 0.0


def _historical_stock_breakout_index(
    bars: list[dict[str, object]],
    short_ma: int,
    long_ma: int,
    history_start_at: str,
    board_breakout_at: str,
) -> int | None:
    if len(bars) < max(short_ma, long_ma) + 1 or not history_start_at or not board_breakout_at:
        return None
    closes = [float(row["close"]) for row in bars]
    short_values = moving_average(closes, short_ma)
    long_values = moving_average(closes, long_ma)
    eligible = [
        index
        for index in _breakout_indices(closes, short_values, long_values)
        if history_start_at <= str(bars[index]["trade_date"]) < board_breakout_at
    ]
    return eligible[-1] if eligible else None


def _lead_bar_count(board_bars: list[dict[str, object]], stock_breakout_at: str | None, board_breakout_at: str) -> int:
    if not stock_breakout_at or not board_breakout_at:
        return 0
    return sum(
        1
        for row in board_bars
        if stock_breakout_at < str(row["trade_date"]) <= board_breakout_at
    )


def _time_index(bars: list[dict[str, object]], trade_date: str) -> int | None:
    return next((index for index, row in enumerate(bars) if str(row["trade_date"]) == trade_date), None)


def _breakout_indices(
    closes: list[float],
    short_values: list[float | None],
    long_values: list[float | None],
) -> list[int]:
    return [
        index
        for index in range(1, len(closes))
        if _is_breakout(closes, short_values, long_values, index)
    ]


def _breakdown_indices(
    closes: list[float],
    short_values: list[float | None],
    long_values: list[float | None],
) -> list[int]:
    return [
        index
        for index in range(1, len(closes))
        if _is_breakdown(closes, short_values, long_values, index)
    ]


def _is_breakout(
    closes: list[float],
    short_values: list[float | None],
    long_values: list[float | None],
    index: int,
) -> bool:
    current_short = short_values[index]
    current_long = long_values[index]
    previous_short = short_values[index - 1]
    previous_long = long_values[index - 1]
    if None in {current_short, current_long, previous_short, previous_long}:
        return False
    previously_above_both = closes[index - 1] > float(previous_short) and closes[index - 1] > float(previous_long)
    currently_above_both = closes[index] > float(current_short) and closes[index] > float(current_long)
    return not previously_above_both and currently_above_both


def _is_breakdown(
    closes: list[float],
    short_values: list[float | None],
    long_values: list[float | None],
    index: int,
) -> bool:
    current_short = short_values[index]
    current_long = long_values[index]
    previous_short = short_values[index - 1]
    previous_long = long_values[index - 1]
    if None in {current_short, current_long, previous_short, previous_long}:
        return False
    previously_below_both = closes[index - 1] < float(previous_short) and closes[index - 1] < float(previous_long)
    currently_below_both = closes[index] < float(current_short) and closes[index] < float(current_long)
    return not previously_below_both and currently_below_both


def _trend_confirms_cross(closes: list[float], index: int, direction: str) -> bool:
    if direction == "breakout":
        return closes[index] > closes[index - 1] and _prior_trend_confirms(closes, index, direction)
    return closes[index] < closes[index - 1] and _prior_trend_confirms(closes, index, direction)


def _cross_confirmation(
    closes: list[float],
    values_by_window: list[list[float | None]],
    index: int,
    direction: str,
    completed_bars: int,
) -> str:
    if _trend_confirms_cross(closes, index, direction):
        return "trend"
    confirm_end = index + CROSS_HOLD_CONFIRM_BARS
    if confirm_end <= completed_bars:
        holds = all(
            all(
                values[bar_index] is not None
                and (
                    closes[bar_index] > float(values[bar_index])
                    if direction == "breakout"
                    else closes[bar_index] < float(values[bar_index])
                )
                for values in values_by_window
            )
            for bar_index in range(index, confirm_end)
        )
        if holds:
            return "rebound" if direction == "breakout" else "pullback"
    opposite = "breakdown" if direction == "breakout" else "breakout"
    for bar_index in range(index + 1, completed_bars):
        if _prior_trend_confirms(closes, bar_index, opposite) and all(
            values[bar_index] is not None
            and (
                closes[bar_index] < float(values[bar_index])
                if direction == "breakout"
                else closes[bar_index] > float(values[bar_index])
            )
            for values in values_by_window
        ):
            return "failed"
    return "pending"


def _prior_trend_confirms(closes: list[float], index: int, direction: str) -> bool:
    start = max(0, index - CROSS_TREND_LOOKBACK_BARS)
    prior = closes[start:index]
    if not prior:
        return False
    sample = min(5, max(1, len(prior) // 2))
    early_average = sum(prior[:sample]) / sample
    late_average = sum(prior[-sample:]) / sample
    if direction == "breakout":
        return late_average >= early_average
    return late_average <= early_average
