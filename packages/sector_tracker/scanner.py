from __future__ import annotations

from typing import Sequence


def moving_average(values: Sequence[float], window: int) -> list[float | None]:
    output: list[float | None] = []
    running = 0.0
    for index, value in enumerate(values):
        running += value
        if index >= window:
            running -= values[index - window]
        output.append(running / window if index + 1 >= window else None)
    return output


def scan_sector(
    bars: list[dict[str, object]],
    short_ma: int = 77,
    long_ma: int = 99,
) -> dict[str, object]:
    required = max(short_ma, long_ma) + 1
    if len(bars) < required:
        return {
            "status": "missing",
            "ready": False,
            "bars": len(bars),
            "required_bars": required,
            "signal_now": False,
            "last_breakout_at": None,
        }

    closes = [float(row["close"]) for row in bars]
    short_values = moving_average(closes, short_ma)
    long_values = moving_average(closes, long_ma)
    breakout_indices = [
        index
        for index in range(1, len(bars))
        if _is_breakout(closes, short_values, long_values, index)
    ]
    latest_index = len(bars) - 1
    latest_short = float(short_values[latest_index] or 0)
    latest_long = float(long_values[latest_index] or 0)
    latest_close = closes[latest_index]
    threshold = max(latest_short, latest_long)
    distance_pct = (latest_close / threshold - 1) * 100 if threshold else 0.0
    signal_now = bool(breakout_indices and breakout_indices[-1] == latest_index)
    if signal_now:
        status = "breakout"
    elif latest_close > latest_short and latest_close > latest_long:
        status = "above"
    elif distance_pct >= -1:
        status = "near"
    else:
        status = "below"

    last_index = breakout_indices[-1] if breakout_indices else None
    return {
        "status": status,
        "ready": True,
        "bars": len(bars),
        "required_bars": required,
        "signal_now": signal_now,
        "last_breakout_at": bars[last_index]["trade_date"] if last_index is not None else None,
        "latest_at": bars[-1]["trade_date"],
        "latest_close": round(latest_close, 4),
        "short_ma": round(latest_short, 4),
        "long_ma": round(latest_long, 4),
        "distance_pct": round(distance_pct, 3),
    }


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
