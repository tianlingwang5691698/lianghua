from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.rank_multi_timeframe_early_pool import _is_market_index
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR


DEFAULT_CONFIRMATION = {
    "confirm_window_hours": 16.0,
    "min_60m_momentum_pct": -0.005,
    "min_60m_ma13_bias_pct": 0.0,
    "min_60m_ma13_ma34_gap_pct": -0.015,
    "min_60m_macd_hist_pct": -0.006,
    "min_lead_score": 12.0,
}

DEFAULT_EXIT = {
    "target_pct": 0.065,
    "stop_loss_pct": 0.022,
    "trailing_activation_pct": 0.038,
    "trailing_giveback_pct": 0.016,
    "max_hold_bars": 24,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate lower-period triggers confirmed by 60m structure.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--lead-periods", nargs="*", default=["5m", "15m"])
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_micro_trigger_validation.json")
    args = parser.parse_args()

    symbols = [symbol for symbol in research_symbols(args.themes) if not _is_market_index(symbol)]
    scenarios = [
        validate_period(args.market_cache_dir, symbols, lead_period, args.limit)
        for lead_period in args.lead_periods
    ]
    best = max(scenarios, key=lambda row: (bool(row["target_met"]), float(row["average_return"]), float(row["closed_trades"])), default=None)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_micro_trigger_validation",
        "rule": "lower-period reclaim/MACD recovery trigger -> next 60m trend confirmation -> managed exit",
        "symbols": symbols,
        "scenarios": scenarios,
        "best": best,
        "promotion_ready": bool(best and best["target_met"]),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "best": compact_summary(best),
        "promotion_ready": payload["promotion_ready"],
    }, ensure_ascii=False))


def validate_period(market_cache_dir: Path, symbols: list[str], lead_period: str, limit: int) -> dict[str, object]:
    return validate_period_with_params(market_cache_dir, symbols, lead_period, limit, DEFAULT_CONFIRMATION, DEFAULT_EXIT)


def validate_period_with_params(
    market_cache_dir: Path,
    symbols: list[str],
    lead_period: str,
    limit: int,
    confirmation: dict[str, float],
    exit_params: dict[str, float],
) -> dict[str, object]:
    trades: list[dict[str, object]] = []
    symbol_rows: list[dict[str, object]] = []
    for symbol in symbols:
        lead_rows = load_rows(market_cache_dir, symbol, lead_period, limit)
        sixty_rows = load_rows(market_cache_dir, symbol, "60m", limit)
        symbol_trades = simulate_symbol(symbol, lead_rows, sixty_rows, lead_period, confirmation, exit_params)
        trades.extend(symbol_trades)
        symbol_rows.append({"symbol": symbol, "trades": len(symbol_trades)})
    summary = summarize_trades(trades, symbol_count=len(symbols))
    return {
        "lead_period": lead_period,
        **summary,
        "target_met": target_met(summary),
        "symbols_with_trades": sum(1 for row in symbol_rows if int(row["trades"]) > 0),
        "symbol_rows": symbol_rows,
        "confirmation": confirmation,
        "exit_params": exit_params,
        "sample_trades": trades[:20],
    }


def simulate_symbol(
    symbol: str,
    lead_rows: list[dict[str, Any]],
    sixty_rows: list[dict[str, Any]],
    lead_period: str,
    confirmation: dict[str, float] | None = None,
    exit_params: dict[str, float] | None = None,
) -> list[dict[str, object]]:
    confirmation = confirmation or DEFAULT_CONFIRMATION
    exit_params = exit_params or DEFAULT_EXIT
    triggers = lead_trigger_times(lead_rows, min_score=float(confirmation.get("min_lead_score", 12.0)))
    if not triggers or len(sixty_rows) < 80:
        return []
    trades: list[dict[str, object]] = []
    next_allowed_index = 0
    for trigger_time in triggers:
        entry_index = next_confirmed_60m_index(sixty_rows, trigger_time, start=next_allowed_index, confirmation=confirmation)
        if entry_index is None:
            continue
        trade = simulate_exit(symbol, sixty_rows, entry_index, lead_period, trigger_time, **exit_params)
        if trade is None:
            continue
        trades.append(trade)
        next_allowed_index = int(trade["exit_index"]) + 1
    return trades


def lead_trigger_times(rows: list[dict[str, Any]], *, min_score: float = 12.0) -> list[dt.datetime]:
    closes = [to_float(row.get("close")) for row in rows]
    volumes = [to_float(row.get("volume")) for row in rows]
    ma7 = sma_series(closes, 7)
    ma13 = sma_series(closes, 13)
    ma34 = sma_series(closes, 34)
    volume_ma = sma_series(volumes, 20)
    hist = macd_hist(closes)
    output: list[dt.datetime] = []
    for index, row in enumerate(rows):
        if lead_event_score(index, closes, volumes, ma7, ma13, ma34, volume_ma, hist) < min_score:
            continue
        parsed = parse_time(str(row.get("trade_date") or row.get("time") or ""))
        if parsed is not None:
            output.append(parsed)
    return output


def lead_event_score(
    index: int,
    closes: list[float],
    volumes: list[float],
    ma7: list[float | None],
    ma13: list[float | None],
    ma34: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
) -> float:
    if index < 34 or index < 6:
        return -1.0
    close = closes[index]
    previous = closes[index - 6]
    fast = float(ma7[index] or 0)
    mid = float(ma13[index] or 0)
    trend = float(ma34[index] or 0)
    volume_base = float(volume_ma[index] or 0)
    if min(close, previous, fast, mid, trend, volume_base) <= 0:
        return -1.0
    momentum = close / previous - 1
    volume_ratio = volumes[index] / volume_base
    reclaim = close > fast > mid and mid >= trend * 0.985
    macd_recover = hist[index] > hist[index - 1] > min(hist[index - 5:index]) and hist[index] > -close * 0.006
    if not reclaim or not macd_recover or momentum < 0 or volume_ratio < 0.8:
        return -1.0
    return round(momentum * 300 + min(volume_ratio, 3.0) * 8, 4)


def next_confirmed_60m_index(
    rows: list[dict[str, Any]],
    trigger_time: dt.datetime,
    *,
    start: int,
    confirmation: dict[str, float] | None = None,
) -> int | None:
    confirmation = confirmation or DEFAULT_CONFIRMATION
    confirm_window_hours = float(confirmation.get("confirm_window_hours", 16.0))
    min_momentum = float(confirmation.get("min_60m_momentum_pct", -0.005))
    min_ma13_bias = float(confirmation.get("min_60m_ma13_bias_pct", 0.0))
    min_ma_gap = float(confirmation.get("min_60m_ma13_ma34_gap_pct", -0.015))
    min_macd_hist_pct = float(confirmation.get("min_60m_macd_hist_pct", -0.006))
    closes = [to_float(row.get("close")) for row in rows]
    ma13 = sma_series(closes, 13)
    ma34 = sma_series(closes, 34)
    hist = macd_hist(closes)
    for index in range(max(34, start), len(rows)):
        row_time = parse_time(str(rows[index].get("trade_date") or rows[index].get("time") or ""))
        if row_time is None or row_time < trigger_time:
            continue
        if row_time > trigger_time + dt.timedelta(hours=confirm_window_hours):
            return None
        close = closes[index]
        previous = closes[index - 6]
        if min(close, previous, float(ma13[index] or 0), float(ma34[index] or 0)) <= 0:
            continue
        ma13_value = float(ma13[index] or 0)
        ma34_value = float(ma34[index] or 0)
        trend_ok = close / ma13_value - 1 >= min_ma13_bias and ma13_value / ma34_value - 1 >= min_ma_gap
        momentum_ok = close / previous - 1 >= min_momentum
        macd_ok = hist[index] > hist[index - 1] and hist[index] / close >= min_macd_hist_pct
        if trend_ok and momentum_ok and macd_ok:
            return index
    return None


def simulate_exit(
    symbol: str,
    rows: list[dict[str, Any]],
    entry_index: int,
    lead_period: str,
    trigger_time: dt.datetime,
    *,
    target_pct: float = 0.065,
    stop_loss_pct: float = 0.022,
    trailing_activation_pct: float = 0.038,
    trailing_giveback_pct: float = 0.016,
    max_hold_bars: int = 24,
) -> dict[str, object] | None:
    entry = rows[entry_index]
    entry_price = to_float(entry.get("close"))
    if entry_price <= 0:
        return None
    peak = entry_price
    for index in range(entry_index + 1, min(len(rows), entry_index + max_hold_bars + 1)):
        row = rows[index]
        high = to_float(row.get("high"))
        low = to_float(row.get("low"))
        close = to_float(row.get("close"))
        peak = max(peak, high, close)
        stop_price = entry_price * (1 - stop_loss_pct)
        target_price = entry_price * (1 + target_pct)
        trailing_price = peak * (1 - trailing_giveback_pct) if peak / entry_price - 1 >= trailing_activation_pct else 0.0
        exit_price = 0.0
        reason = ""
        if low <= stop_price:
            exit_price = stop_price
            reason = "stop"
        elif high >= target_price:
            exit_price = target_price
            reason = "target"
        elif trailing_price and low <= trailing_price:
            exit_price = trailing_price
            reason = "trail"
        elif index == min(len(rows), entry_index + max_hold_bars + 1) - 1:
            exit_price = close
            reason = "time"
        if exit_price <= 0:
            continue
        return {
            "symbol": symbol,
            "lead_period": lead_period,
            "trigger_time": trigger_time.isoformat(sep=" "),
            "entry_time": str(entry.get("trade_date") or entry.get("time") or ""),
            "exit_time": str(row.get("trade_date") or row.get("time") or ""),
            "entry_index": entry_index,
            "exit_index": index,
            "entry_price": round(entry_price, 4),
            "exit_price": round(exit_price, 4),
            "return": round(exit_price / entry_price - 1, 4),
            "holding_days": round((index - entry_index) / 4, 4),
            "exit_reason": reason,
        }
    return None


def summarize_trades(trades: list[dict[str, object]], *, symbol_count: int) -> dict[str, object]:
    if not trades:
        return {
            "trade_count": 0,
            "closed_trades": 0.0,
            "average_return": 0.0,
            "win_rate": 0.0,
            "average_holding_days": 0.0,
            "profit_factor": 0.0,
        }
    returns = [float(row["return"]) for row in trades]
    wins = [value for value in returns if value > 0]
    losses = [abs(value) for value in returns if value < 0]
    return {
        "trade_count": len(trades),
        "closed_trades": round(len(trades) / max(symbol_count, 1), 4),
        "average_return": round(sum(returns) / len(returns), 4),
        "win_rate": round(len(wins) / len(returns), 4),
        "average_holding_days": round(sum(float(row["holding_days"]) for row in trades) / len(trades), 4),
        "profit_factor": round(sum(wins) / sum(losses), 4) if losses else 99.0,
    }


def target_met(summary: dict[str, object]) -> bool:
    return (
        float(summary["average_return"]) >= 0.05
        and float(summary["win_rate"]) >= 0.55
        and float(summary["closed_trades"]) >= 2.0
        and float(summary["average_holding_days"]) <= 6.0
    )


def compact_summary(row: dict[str, object] | None) -> dict[str, object] | None:
    if row is None:
        return None
    return {
        "lead_period": row["lead_period"],
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "average_holding_days": row["average_holding_days"],
        "target_met": row["target_met"],
    }


def load_rows(market_cache_dir: Path, symbol: str, period: str, limit: int) -> list[dict[str, Any]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    rows = [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []
    return rows[-limit:]


def sma_series(values: list[float], window: int) -> list[float | None]:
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


def macd_hist(closes: list[float]) -> list[float]:
    ema12 = ema(closes, 12)
    ema26 = ema(closes, 26)
    dif = [a - b for a, b in zip(ema12, ema26)]
    dea = ema(dif, 9)
    return [(d - e) * 2 for d, e in zip(dif, dea)]


def ema(values: list[float], window: int) -> list[float]:
    if not values:
        return []
    alpha = 2 / (window + 1)
    output = [values[0]]
    for value in values[1:]:
        output.append(value * alpha + output[-1] * (1 - alpha))
    return output


def parse_time(value: str) -> dt.datetime | None:
    text = value.strip()
    if not text:
        return None
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(text[: len(pattern)], pattern)
        except ValueError:
            continue
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        return None


def to_float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
