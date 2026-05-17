from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from statistics import median
from typing import Any

from strategy_optimizer.search_strategy_candidates import _symbols_with_periods


DEFAULT_MARKET_CACHE_DIR = Path("data/cache/market")
DEFAULT_ARTIFACTS_DIR = Path("strategy_optimizer/artifacts")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate whether lower-period anomalies lead higher-period moves.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--low-period", default="5m")
    parser.add_argument("--high-period", default="60m")
    parser.add_argument("--top", type=int, default=80)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = validate_micro_to_macro_lead(
        args.market_cache_dir,
        low_period=args.low_period,
        high_period=args.high_period,
        top=args.top,
    )
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_micro_to_macro_lead_validation",
        "rule": "lower-period stabilization before higher-period breakout/downbreak",
        "low_period": args.low_period,
        "high_period": args.high_period,
        **rows,
    }
    output_path = args.output or args.artifacts_dir / f"micro_to_macro_lead_{args.low_period}_{args.high_period}.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "symbols": rows["symbols"],
        "up_coverage": rows["up"]["coverage"],
        "up_avg_lead_hours": rows["up"]["avg_lead_hours"],
        "down_coverage": rows["down"]["coverage"],
        "down_avg_lead_hours": rows["down"]["avg_lead_hours"],
    }, ensure_ascii=False))


def validate_micro_to_macro_lead(
    market_cache_dir: Path,
    *,
    low_period: str = "5m",
    high_period: str = "60m",
    top: int = 80,
    high_lookback: int = 20,
    high_forward_bars: int = 4,
    high_move_pct: float = 0.035,
    lead_lookback_hours: float = 24.0,
) -> dict[str, object]:
    symbols = sorted(set(_symbols_with_periods(market_cache_dir, [low_period, high_period])))[:top]
    up_cases: list[dict[str, object]] = []
    down_cases: list[dict[str, object]] = []
    high_up_events = 0
    high_down_events = 0

    for symbol in symbols:
        low_rows = _load_rows(market_cache_dir, symbol, low_period)
        high_rows = _load_rows(market_cache_dir, symbol, high_period)
        low_up = _low_stabilization_events(low_rows, direction="up")
        low_down = _low_stabilization_events(low_rows, direction="down")
        high_up = _high_move_events(
            high_rows,
            direction="up",
            lookback=high_lookback,
            forward_bars=high_forward_bars,
            move_pct=high_move_pct,
        )
        high_down = _high_move_events(
            high_rows,
            direction="down",
            lookback=high_lookback,
            forward_bars=high_forward_bars,
            move_pct=high_move_pct,
        )
        high_up_events += len(high_up)
        high_down_events += len(high_down)
        up_cases.extend(_match_leads(symbol, high_up, low_up, lead_lookback_hours))
        down_cases.extend(_match_leads(symbol, high_down, low_down, lead_lookback_hours))

    return {
        "symbols": len(symbols),
        "up": _summarize(up_cases, high_up_events),
        "down": _summarize(down_cases, high_down_events),
        "examples": {
            "up": up_cases[:10],
            "down": down_cases[:10],
        },
    }


def _match_leads(
    symbol: str,
    high_events: list[dict[str, object]],
    low_events: list[dict[str, object]],
    lead_lookback_hours: float,
) -> list[dict[str, object]]:
    matched: list[dict[str, object]] = []
    low_times = [(event["time"], event) for event in low_events if isinstance(event.get("time"), dt.datetime)]
    for high_event in high_events:
        high_time = high_event.get("time")
        if not isinstance(high_time, dt.datetime):
            continue
        window_start = high_time - dt.timedelta(hours=lead_lookback_hours)
        candidates = [(time, event) for time, event in low_times if window_start <= time < high_time]
        if not candidates:
            continue
        low_time, low_event = candidates[-1]
        lead_hours = (high_time - low_time).total_seconds() / 3600
        matched.append({
            "symbol": symbol,
            "low_time": low_time.isoformat(sep=" "),
            "high_time": high_time.isoformat(sep=" "),
            "lead_hours": round(lead_hours, 2),
            "low_score": low_event["score"],
            "high_forward_return": high_event["forward_return"],
        })
    return matched


def _low_stabilization_events(rows: list[dict[str, object]], *, direction: str) -> list[dict[str, object]]:
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    volume_ma = _sma(volumes, 20)
    hist = _macd_hist(closes)
    events: list[dict[str, object]] = []
    prev_ok = False
    for index in range(34, len(rows)):
        if not _has_values(index, ma7, ma13, ma34, volume_ma):
            continue
        close = closes[index]
        if close <= 0:
            continue
        if direction == "up":
            ok = (
                close > float(ma7[index] or 0) > float(ma13[index] or 0)
                and float(ma13[index] or 0) >= float(ma34[index] or 0) * 0.985
                and hist[index] > hist[index - 1] > min(hist[index - 5:index])
                and close / closes[index - 6] - 1 > 0
            )
        else:
            ok = (
                close < float(ma7[index] or 0) < float(ma13[index] or 0)
                and float(ma13[index] or 0) <= float(ma34[index] or 0) * 1.015
                and hist[index] < hist[index - 1] < max(hist[index - 5:index])
                and close / closes[index - 6] - 1 < 0
            )
        volume_ratio = volumes[index] / float(volume_ma[index] or 1)
        if ok and not prev_ok and volume_ratio >= 0.75:
            events.append({
                "time": _parse_time(rows[index]),
                "score": round(abs(close / closes[index - 6] - 1) * 300 + min(volume_ratio, 3.0) * 8, 4),
            })
        prev_ok = ok
    return [event for event in events if event["time"] is not None]


def _high_move_events(
    rows: list[dict[str, object]],
    *,
    direction: str,
    lookback: int,
    forward_bars: int,
    move_pct: float,
) -> list[dict[str, object]]:
    closes = [_float(row.get("close")) for row in rows]
    events: list[dict[str, object]] = []
    for index in range(lookback, len(rows) - forward_bars):
        close = closes[index]
        if close <= 0:
            continue
        future_close = closes[index + forward_bars]
        forward_return = future_close / close - 1 if close > 0 else 0.0
        if direction == "up":
            prior_high = max(closes[index - lookback:index])
            trigger = close >= prior_high and forward_return >= move_pct
        else:
            prior_low = min(closes[index - lookback:index])
            trigger = close <= prior_low and forward_return <= -move_pct
        if trigger:
            events.append({
                "time": _parse_time(rows[index]),
                "forward_return": round(forward_return, 4),
            })
    return [event for event in events if event["time"] is not None]


def _summarize(cases: list[dict[str, object]], total_high_events: int) -> dict[str, object]:
    lead_hours = [float(case["lead_hours"]) for case in cases]
    forward_returns = [float(case["high_forward_return"]) for case in cases]
    return {
        "high_events": total_high_events,
        "matched": len(cases),
        "coverage": round(len(cases) / total_high_events, 4) if total_high_events else 0.0,
        "avg_lead_hours": round(sum(lead_hours) / len(lead_hours), 2) if lead_hours else 0.0,
        "median_lead_hours": round(float(median(lead_hours)), 2) if lead_hours else 0.0,
        "avg_forward_return": round(sum(forward_returns) / len(forward_returns), 4) if forward_returns else 0.0,
    }


def _load_rows(market_cache_dir: Path, symbol: str, period: str) -> list[dict[str, object]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []


def _parse_time(row: dict[str, object]) -> dt.datetime | None:
    value = row.get("trade_date") or row.get("time") or row.get("date")
    if not value:
        return None
    text = str(value).strip()
    if len(text) == 10:
        text = f"{text} 15:00:00"
    if len(text) == 16:
        text = f"{text}:00"
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        return None


def _sma(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if window <= 0:
        return output
    running = 0.0
    for index, value in enumerate(values):
        running += value
        if index >= window:
            running -= values[index - window]
        if index >= window - 1:
            output[index] = running / window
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


def _has_values(index: int, *series: list[float | None]) -> bool:
    return all(index < len(item) and item[index] is not None for item in series)


def _float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
