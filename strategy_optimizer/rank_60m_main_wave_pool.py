from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from app.api.data import symbol_name

from strategy_optimizer.optimize_60m_return import _load_daily_rows, _symbol_strength_score
from strategy_optimizer.rank_60m_pool import _float, _load_period_rows, _mean, _return
from strategy_optimizer.rank_elite_pool import _round_float, _symbol_group
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR, _symbols_with_periods


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank a research-only 60m main-wave setup stock pool.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=24)
    parser.add_argument("--min-score", type=float, default=0.0)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = rank_60m_main_wave_pool(args.market_cache_dir, top=args.top, min_score=args.min_score)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_main_wave_setup_pool",
        "period": "60m",
        "top": args.top,
        "min_score": args.min_score,
        "rule": "daily strength + 60m compression/near-breakout/MA alignment + 15m early-warning score + relative strength vs 000001.SH",
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / "60m_main_wave_pool.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "count": len(rows),
        "top_symbol": rows[0]["symbol"] if rows else None,
        "top_score": rows[0]["score"] if rows else None,
    }, ensure_ascii=False))


def rank_60m_main_wave_pool(
    market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR,
    *,
    top: int = 24,
    min_score: float = 0.0,
    context_symbol: str = "000001.SH",
) -> list[dict[str, object]]:
    context_rows = _load_period_rows(market_cache_dir, context_symbol, "60m")
    rows = []
    for symbol in _symbols_with_periods(market_cache_dir, ["60m"]):
        score = score_60m_main_wave_symbol(market_cache_dir, symbol, context_rows=context_rows)
        if score is not None and bool(score["setup_ok"]) and float(score["score"]) >= min_score:
            rows.append(score)
    rows.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["compression_score"]),
            float(row["relative_strength_12"]),
            float(row["momentum_24"]),
        ),
        reverse=True,
    )
    return [{"rank": rank, **row} for rank, row in enumerate(rows[: max(top, 0)], start=1)]


def score_60m_main_wave_symbol(
    market_cache_dir: Path,
    symbol: str,
    *,
    context_rows: list[dict[str, object]] | None = None,
) -> dict[str, object] | None:
    day_strength = _symbol_strength_score(market_cache_dir, symbol)
    day_rows = _load_daily_rows(market_cache_dir, symbol)
    rows = _load_period_rows(market_cache_dir, symbol, "60m")
    lead_rows = _load_period_rows(market_cache_dir, symbol, "15m")
    if day_strength is None or len(day_rows) < 60 or len(rows) < 40:
        return None
    closes = [_float(row.get("close")) for row in rows]
    highs = [_float(row.get("high")) for row in rows]
    lows = [_float(row.get("low")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    latest = rows[-1]
    close = closes[-1]
    if close <= 0:
        return None

    ma7 = _mean(closes[-7:])
    ma13 = _mean(closes[-13:])
    ma34 = _mean(closes[-34:])
    ma_alignment = close > ma13 and ma13 >= ma34 * 0.985 and ma7 >= ma13 * 0.99
    momentum_12 = _return(closes, 12)
    momentum_24 = _return(closes, 24)
    recent_high = max(highs[-24:])
    recent_low = min(lows[-24:])
    compression_12 = (max(highs[-12:]) / min(lows[-12:]) - 1) if min(lows[-12:]) > 0 else 0.0
    compression_24 = (recent_high / recent_low - 1) if recent_low > 0 else 0.0
    compression_score = max(0.0, 1 - min(compression_12, 0.28) / 0.28)
    near_breakout = close / recent_high - 1 if recent_high > 0 else 0.0
    volume_base = _mean(volumes[-20:-1])
    volume_ratio = volumes[-1] / volume_base if volume_base > 0 else 0.0
    context = context_rows if context_rows is not None else _load_period_rows(market_cache_dir, "000001.SH", "60m")
    context_momentum_12 = _return([_float(row.get("close")) for row in context], 12) if len(context) >= 13 else 0.0
    relative_strength_12 = momentum_12 - context_momentum_12
    lead_score = _lead_warning_score(lead_rows, latest_time=str(latest.get("trade_date") or ""))
    day_closes = [_float(row.get("close")) for row in day_rows]
    daily_ma20 = _mean(day_closes[-20:])
    daily_ma60 = _mean(day_closes[-60:])
    daily_trend_ok = day_closes[-1] > daily_ma20 and day_closes[-1] > daily_ma60

    setup_ok = (
        daily_trend_ok
        and ma_alignment
        and compression_12 <= 0.28
        and compression_24 <= 0.35
        and near_breakout >= -0.12
        and momentum_24 >= -0.04
        and relative_strength_12 >= -0.08
    )
    group = _symbol_group(symbol)
    score = (
        float(day_strength["score"]) * 0.85
        + compression_score * 18
        + max(momentum_12, -0.08) * 120
        + max(momentum_24, -0.12) * 80
        + max(relative_strength_12, -0.08) * 150
        + lead_score * 0.35
        + min(volume_ratio, 3.0) * 4
        + max(near_breakout, -0.12) * 80
        + (10 if ma_alignment else -10)
        + (6 if daily_trend_ok else -12)
        + (6 if group["is_leader"] else 0)
    )
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "sector": group["name"],
        "sector_code": group["code"],
        "is_leader": group["is_leader"],
        "score": round(score, 4),
        "latest_time": str(latest.get("trade_date") or ""),
        "latest_close": _round_float(close),
        "daily_score": day_strength["score"],
        "daily_momentum_20d": day_strength["momentum_20d"],
        "daily_momentum_5d": day_strength["momentum_5d"],
        "momentum_12": round(momentum_12, 4),
        "momentum_24": round(momentum_24, 4),
        "compression_12": round(compression_12, 4),
        "compression_24": round(compression_24, 4),
        "compression_score": round(compression_score, 4),
        "near_breakout": round(near_breakout, 4),
        "volume_ratio_60m": round(volume_ratio, 4),
        "relative_strength_12": round(relative_strength_12, 4),
        "lead_15m_score": round(lead_score, 4),
        "lead_15m_ok": lead_score >= 12,
        "ma_alignment": ma_alignment,
        "daily_trend_ok": daily_trend_ok,
        "setup_ok": setup_ok,
        "reasons": _reasons(compression_12, near_breakout, relative_strength_12, volume_ratio, lead_score, ma_alignment, daily_trend_ok, bool(group["is_leader"])),
        "decision": "进入60分钟主升启动研究池",
    }


def _reasons(
    compression: float,
    near_breakout: float,
    relative_strength: float,
    volume_ratio: float,
    lead_score: float,
    ma_alignment: bool,
    daily_trend_ok: bool,
    is_leader: bool,
) -> list[str]:
    reasons = []
    if daily_trend_ok:
        reasons.append("日线趋势向上")
    if compression <= 0.12:
        reasons.append("60分钟压缩充分")
    elif compression <= 0.22:
        reasons.append("60分钟压缩可用")
    if near_breakout >= -0.035:
        reasons.append("接近60分钟突破位")
    if relative_strength >= 0.01:
        reasons.append("强于沪指")
    if volume_ratio >= 1.2:
        reasons.append("量能抬升")
    if lead_score >= 12:
        reasons.append("15分钟提前异动")
    if ma_alignment:
        reasons.append("60分钟均线支撑")
    if is_leader:
        reasons.append("板块核心股")
    return reasons or ["观察"]


def _lead_warning_score(rows: list[dict[str, object]], *, latest_time: str, lookback_hours: float = 24.0) -> float:
    if len(rows) < 40:
        return 0.0
    latest_dt = _parse_time(latest_time)
    if latest_dt is None:
        return 0.0
    window_start = latest_dt - dt.timedelta(hours=lookback_hours)
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    ma7 = _sma_series(closes, 7)
    ma13 = _sma_series(closes, 13)
    ma34 = _sma_series(closes, 34)
    volume_ma = _sma_series(volumes, 20)
    hist = _macd_hist(closes)
    best = 0.0
    for index, row in enumerate(rows):
        row_dt = _parse_time(str(row.get("trade_date") or row.get("time") or ""))
        if row_dt is None or row_dt < window_start or row_dt > latest_dt:
            continue
        score = _lead_event_score(index, closes, volumes, ma7, ma13, ma34, volume_ma, hist)
        best = max(best, score)
    return round(best, 4)


def _lead_event_score(
    index: int,
    closes: list[float],
    volumes: list[float],
    ma7: list[float | None],
    ma13: list[float | None],
    ma34: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
) -> float:
    if index < 34 or index < 6 or index < 5:
        return 0.0
    close = closes[index]
    previous = closes[index - 6]
    ma7_value = float(ma7[index] or 0)
    ma13_value = float(ma13[index] or 0)
    ma34_value = float(ma34[index] or 0)
    volume_base = float(volume_ma[index] or 0)
    if min(close, previous, ma7_value, ma13_value, ma34_value, volume_base) <= 0:
        return 0.0
    momentum = close / previous - 1
    volume_ratio = volumes[index] / volume_base
    reclaim = close > ma7_value > ma13_value and ma13_value >= ma34_value * 0.985
    macd_recover = hist[index] > hist[index - 1] > min(hist[index - 5:index]) and hist[index] > -close * 0.006
    if not reclaim or not macd_recover or momentum <= 0 or volume_ratio < 0.75:
        return 0.0
    return round(momentum * 300 + min(volume_ratio, 3.0) * 8, 4)


def _sma_series(values: list[float], window: int) -> list[float | None]:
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


def _parse_time(value: str) -> dt.datetime | None:
    text = value.strip()
    if not text:
        return None
    if len(text) == 16:
        text = f"{text}:00"
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(text[: len(pattern)], pattern)
        except ValueError:
            continue
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        return None


if __name__ == "__main__":
    main()
