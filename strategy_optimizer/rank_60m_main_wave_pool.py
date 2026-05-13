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
        "rule": "daily strength + 60m compression/near-breakout/MA alignment + relative strength vs 000001.SH",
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
        "ma_alignment": ma_alignment,
        "daily_trend_ok": daily_trend_ok,
        "setup_ok": setup_ok,
        "reasons": _reasons(compression_12, near_breakout, relative_strength_12, volume_ratio, ma_alignment, daily_trend_ok, bool(group["is_leader"])),
        "decision": "进入60分钟主升启动研究池",
    }


def _reasons(
    compression: float,
    near_breakout: float,
    relative_strength: float,
    volume_ratio: float,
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
    if ma_alignment:
        reasons.append("60分钟均线支撑")
    if is_leader:
        reasons.append("板块核心股")
    return reasons or ["观察"]


if __name__ == "__main__":
    main()
