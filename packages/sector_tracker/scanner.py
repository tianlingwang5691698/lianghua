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
        "bars_since_breakout": latest_index - last_index if last_index is not None else None,
        "latest_at": bars[-1]["trade_date"],
        "latest_close": round(latest_close, 4),
        "short_ma": round(latest_short, 4),
        "long_ma": round(latest_long, 4),
        "distance_pct": round(distance_pct, 3),
    }


def scan_leading_members(
    board_bars: list[dict[str, object]],
    members: list[dict[str, object]],
    member_bars: dict[str, list[dict[str, object]]],
    short_ma: int = 77,
    long_ma: int = 99,
) -> dict[str, object]:
    board_scan = scan_sector(board_bars, short_ma=short_ma, long_ma=long_ma)
    board_return = _window_return(board_bars, 12)
    enriched: list[dict[str, object]] = []
    leaders: list[dict[str, object]] = []
    for member in members:
        symbol = str(member.get("symbol") or "")
        bars = member_bars.get(symbol, [])
        stock_scan = scan_sector(bars, short_ma=short_ma, long_ma=long_ma)
        stock_return = _window_return(bars, 12)
        volume_ratio = _volume_ratio(bars, 20)
        relative_strength = stock_return - board_return
        recent_breakout = (
            stock_scan.get("status") in {"breakout", "above"}
            and stock_scan.get("bars_since_breakout") is not None
            and int(stock_scan["bars_since_breakout"]) <= 12
        )
        is_leader = bool(recent_breakout and volume_ratio >= 1.5 and relative_strength >= 0.5)
        score = max(0.0, relative_strength) * 12 + min(volume_ratio, 4.0) * 15 + (20 if recent_breakout else 0)
        row = {
            **member,
            "bars": len(bars),
            "status": stock_scan.get("status", "missing"),
            "last_breakout_at": stock_scan.get("last_breakout_at"),
            "bars_since_breakout": stock_scan.get("bars_since_breakout"),
            "distance_pct": stock_scan.get("distance_pct"),
            "volume_ratio": round(volume_ratio, 2),
            "relative_strength_pct": round(relative_strength, 2),
            "is_leading": is_leader,
            "lead_score": round(score, 2),
        }
        enriched.append(row)
        if is_leader:
            leaders.append(row)

    leaders.sort(key=lambda row: float(row["lead_score"]), reverse=True)
    enriched.sort(
        key=lambda row: (
            not bool(row["is_leading"]),
            -float(row.get("lead_score") or 0),
            -float(row.get("change_pct") or -999),
        )
    )
    board_waiting = board_scan.get("status") in {"near", "below"}
    board_near = float(board_scan.get("distance_pct") or -999) >= -2.0
    return {
        "prestart": bool(board_waiting and board_near and len(leaders) >= 2),
        "leading_count": len(leaders),
        "scanned_members": sum(1 for row in enriched if int(row.get("bars") or 0) >= max(short_ma, long_ma) + 1),
        "leaders": leaders,
        "members": enriched,
    }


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
