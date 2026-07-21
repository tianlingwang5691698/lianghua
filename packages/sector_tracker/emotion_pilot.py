from __future__ import annotations

from packages.sector_tracker.scanner import scan_sector


FIB_RATIOS = (0.236, 0.382, 0.5, 0.618, 0.786)


def analyze_emotion_pilot(
    bars_by_period: dict[str, list[dict[str, object]]],
    *,
    symbol: str,
    name: str,
    latest_price: float,
    change_pct: float | None = None,
    as_of: str | None = None,
) -> dict[str, object]:
    day_anchor = _swing_anchor(bars_by_period.get("day") or [], 120)
    sixty_anchor = _swing_anchor(bars_by_period.get("60m") or [], 180)
    week_anchor = _swing_anchor(bars_by_period.get("week") or [], 100)
    if day_anchor is None:
        return {
            "available": False,
            "research_only": True,
            "symbol": symbol,
            "name": name,
            "unavailable_reason": "日线缓存不足或缺少有效波段，先同步全部周期",
        }

    anchors = {
        "day": _anchor_payload(day_anchor),
        "60m": _anchor_payload(sixty_anchor) if sixty_anchor else None,
        "week": _anchor_payload(week_anchor) if week_anchor else None,
    }
    daily_levels = _pullback_levels(day_anchor)
    sixty_levels = _pullback_levels(sixty_anchor) if sixty_anchor else {}
    weekly_levels = _pullback_levels(week_anchor) if week_anchor else {}
    lower_support = daily_levels.get(0.786, latest_price)
    upper_support = weekly_levels.get(0.618, lower_support)
    support_lower, support_upper = sorted((lower_support, upper_support))

    decline_low = _post_peak_low(day_anchor)
    rebound_levels = _rebound_levels(day_anchor.high, decline_low)
    five_bars = bars_by_period.get("5m") or []
    fifteen_bars = bars_by_period.get("15m") or []
    five_scan = scan_sector(five_bars, short_ma=77, long_ma=99) if len(five_bars) >= 100 else {}
    fifteen_scan = scan_sector(fifteen_bars, short_ma=77, long_ma=99) if len(fifteen_bars) >= 100 else {}
    retracement_ratio = _ratio(day_anchor.high - latest_price, day_anchor.high - day_anchor.low)
    rebound_ratio = _ratio(latest_price - decline_low, day_anchor.high - decline_low)

    panic_score = _clamp(
        retracement_ratio / 0.786 * 65
        + min(20.0, max(0.0, -(change_pct or 0.0)) * 2)
        + (5 if five_scan.get("ma_state") == "below_both" else 0)
        + (5 if fifteen_scan.get("ma_state") == "below_both" else 0)
        + (5 if latest_price <= support_upper * 1.03 else 0)
    )
    euphoria_score = _clamp(
        rebound_ratio / 0.618 * 60
        + min(20.0, max(0.0, change_pct or 0.0) * 2)
        + (5 if five_scan.get("ma_state") == "above_both" else 0)
        + (5 if fifteen_scan.get("ma_state") == "above_both" else 0)
        + (10 if latest_price >= rebound_levels[0.236] * 0.98 else 0)
    )
    panic_easing = _panic_is_easing(five_bars, decline_low, latest_price)
    fifteen_close = float(fifteen_bars[-1]["close"]) if fifteen_bars else None
    fifteen_confirmed = bool(fifteen_close is not None and fifteen_close >= support_upper and panic_easing)
    risk_price = min(support_upper * 0.97, max(decline_low, support_lower))
    buy_status, buy_label = _buy_state(
        latest_price,
        support_lower,
        support_upper,
        panic_score,
        panic_easing,
        fifteen_confirmed,
    )
    sell_status, sell_label, nearest_resistance = _sell_state(latest_price, rebound_levels)

    return {
        "available": True,
        "research_only": True,
        "symbol": symbol,
        "name": name,
        "as_of": as_of,
        "latest_price": round(latest_price, 2),
        "change_pct": round(change_pct, 2) if change_pct is not None else None,
        "panic_score": round(panic_score, 1),
        "euphoria_score": round(euphoria_score, 1),
        "emotion_label": _emotion_label(panic_score, euphoria_score, panic_easing),
        "panic_easing": panic_easing,
        "support_zone": {
            "lower": round(support_lower, 2),
            "upper": round(support_upper, 2),
            "daily_786": round(daily_levels.get(0.786, 0.0), 2),
            "weekly_618": round(weekly_levels.get(0.618, 0.0), 2),
            "sixty_618": round(sixty_levels.get(0.618, 0.0), 2) if sixty_levels else None,
            "sixty_786": round(sixty_levels.get(0.786, 0.0), 2) if sixty_levels else None,
        },
        "buy": {
            "status": buy_status,
            "label": buy_label,
            "trigger_price": round(support_upper, 2),
            "risk_price": round(risk_price, 2),
            "fifteen_minute_confirmed": fifteen_confirmed,
            "reasons": [
                f"恐慌分 {panic_score:.1f}",
                "5分钟恐慌衰竭" if panic_easing else "5分钟仍未确认恐慌衰竭",
                "15分钟已站回观察区上沿" if fifteen_confirmed else "等待15分钟收盘站回观察区上沿",
            ],
        },
        "sell": {
            "status": sell_status,
            "label": sell_label,
            "nearest_resistance": round(nearest_resistance, 2) if nearest_resistance is not None else None,
            "reasons": [
                f"亢奋分 {euphoria_score:.1f}",
                "到达压力位后仍需15分钟滞涨确认",
            ],
        },
        "rebound_levels": [
            {
                "ratio": ratio,
                "price": round(price, 2),
                "action": _rebound_action(ratio),
                "distance_pct": round((price / latest_price - 1) * 100, 2) if latest_price else None,
            }
            for ratio, price in rebound_levels.items()
        ],
        "anchors": anchors,
        "period_states": {
            "5m": five_scan.get("ma_state", "missing"),
            "15m": fifteen_scan.get("ma_state", "missing"),
        },
    }


class _Anchor:
    def __init__(self, rows: list[dict[str, object]], low_index: int, high_index: int) -> None:
        self.rows = rows
        self.low_index = low_index
        self.high_index = high_index
        self.low = float(rows[low_index]["low"])
        self.high = float(rows[high_index]["high"])


def _swing_anchor(rows: list[dict[str, object]], lookback: int) -> _Anchor | None:
    window = rows[-lookback:]
    if len(window) < 3:
        return None
    high_index = max(range(len(window)), key=lambda index: float(window[index]["high"]))
    low_range = range(high_index + 1) if high_index > 0 else range(len(window))
    low_index = min(low_range, key=lambda index: float(window[index]["low"]))
    if float(window[high_index]["high"]) <= float(window[low_index]["low"]):
        return None
    return _Anchor(window, low_index, high_index)


def _pullback_levels(anchor: _Anchor | None) -> dict[float, float]:
    if anchor is None:
        return {}
    size = anchor.high - anchor.low
    return {ratio: anchor.high - size * ratio for ratio in FIB_RATIOS}


def _rebound_levels(high: float, low: float) -> dict[float, float]:
    size = max(0.0, high - low)
    return {ratio: low + size * ratio for ratio in (0.236, 0.382, 0.5, 0.618)}


def _post_peak_low(anchor: _Anchor) -> float:
    rows = anchor.rows[anchor.high_index :]
    return min(float(row["low"]) for row in rows) if rows else anchor.low


def _anchor_payload(anchor: _Anchor) -> dict[str, object]:
    return {
        "low": round(anchor.low, 2),
        "low_at": anchor.rows[anchor.low_index]["trade_date"],
        "high": round(anchor.high, 2),
        "high_at": anchor.rows[anchor.high_index]["trade_date"],
    }


def _panic_is_easing(five_bars: list[dict[str, object]], decline_low: float, latest_price: float) -> bool:
    if not five_bars:
        return latest_price >= decline_low * 1.03
    recent = five_bars[-24:]
    recent_low = min(float(row["low"]) for row in recent)
    last_close = float(recent[-1]["close"])
    return latest_price >= decline_low * 1.03 and last_close >= recent_low * 1.03


def _buy_state(
    latest: float,
    lower: float,
    upper: float,
    panic: float,
    easing: bool,
    confirmed: bool,
) -> tuple[str, str]:
    if latest < lower:
        return "invalid", "跌破深度支撑，暂不接刀"
    if confirmed and panic >= 60:
        return "confirmed", "恐慌衰竭与15分钟企稳已确认"
    if lower <= latest <= upper * 1.03 and panic >= 70 and easing:
        return "watch", "处于反弹观察区，等待15分钟确认"
    if latest > upper * 1.12:
        return "avoid_chase", "已明显离开首买区，不追涨"
    return "waiting", "等待恐慌衰竭与15分钟企稳"


def _sell_state(latest: float, levels: dict[float, float]) -> tuple[str, str, float | None]:
    upcoming = [price for price in levels.values() if price >= latest]
    nearest = min(upcoming) if upcoming else None
    if nearest is None:
        return "extended", "已越过主要反弹压力，关注15分钟转弱", None
    distance_pct = (nearest / latest - 1) * 100 if latest else 100
    if distance_pct <= 5:
        return "near", "接近反弹黄金分割压力位", nearest
    return "waiting", "等待接近下一反弹压力位", nearest


def _emotion_label(panic: float, euphoria: float, easing: bool) -> str:
    if panic >= 85:
        return "投降后修复" if easing else "情绪投降"
    if panic >= 70:
        return "恐慌衰竭" if easing else "恐慌扩大"
    if panic >= 50:
        return "恐惧修复" if easing else "恐惧"
    if euphoria >= 85:
        return "情绪亢奋"
    if euphoria >= 65:
        return "乐观偏热"
    return "情绪修复"


def _rebound_action(ratio: float) -> str:
    return {
        0.236: "第一次减仓观察",
        0.382: "第二次减仓观察",
        0.5: "大幅减仓观察",
        0.618: "退出观察",
    }[ratio]


def _ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator > 0 else 0.0


def _clamp(value: float, lower: float = 0.0, upper: float = 100.0) -> float:
    return min(upper, max(lower, value))
