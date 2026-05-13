from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from app.api.data import symbol_name

from strategy_optimizer.optimize_60m_return import _load_daily_rows, _symbol_strength_score
from strategy_optimizer.rank_elite_pool import _round_float, _symbol_group
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR, _symbols_with_periods


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank a research-only 60m ultra-short stock pool.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--min-score", type=float, default=0.0)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = rank_60m_pool(args.market_cache_dir, top=args.top, min_score=args.min_score)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_ultra_short_pool",
        "period": "60m",
        "top": args.top,
        "min_score": args.min_score,
        "rule": "daily trend strength + 60m momentum/volume/close-position + relative strength vs 000001.SH",
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / "60m_ultra_short_pool.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "count": len(rows),
        "top_symbol": rows[0]["symbol"] if rows else None,
        "top_score": rows[0]["score"] if rows else None,
    }, ensure_ascii=False))


def rank_60m_pool(
    market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR,
    *,
    top: int = 12,
    min_score: float = 0.0,
    context_symbol: str = "000001.SH",
) -> list[dict[str, object]]:
    context_rows = _load_period_rows(market_cache_dir, context_symbol, "60m")
    scored_rows = []
    for symbol in _symbols_with_periods(market_cache_dir, ["60m"]):
        score = score_60m_symbol(market_cache_dir, symbol, context_rows=context_rows)
        if score is not None:
            scored_rows.append(score)
    sector_context = _sector_context(scored_rows)
    rows = []
    for score in scored_rows:
        code = str(score.get("sector_code") or "")
        context = sector_context.get(code, {})
        score = {**score, **context}
        if score is not None and bool(score["continuation_ok"]) and bool(score["sector_sync_ok"]) and float(score["score"]) >= min_score:
            rows.append(score)
    rows.sort(key=lambda row: (float(row["score"]), float(row["relative_strength_12"]), float(row["momentum_12"])), reverse=True)
    return [{"rank": rank, **row} for rank, row in enumerate(rows[: max(top, 0)], start=1)]


def score_60m_symbol(
    market_cache_dir: Path,
    symbol: str,
    *,
    context_rows: list[dict[str, object]] | None = None,
) -> dict[str, object] | None:
    day_strength = _symbol_strength_score(market_cache_dir, symbol)
    rows = _load_period_rows(market_cache_dir, symbol, "60m")
    if day_strength is None or len(rows) < 34:
        return None
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    latest = rows[-1]
    close = closes[-1]
    if close <= 0:
        return None
    momentum_6 = _return(closes, 6)
    momentum_12 = _return(closes, 12)
    momentum_24 = _return(closes, 24)
    volume_ratio = volumes[-1] / _mean(volumes[-20:]) if _mean(volumes[-20:]) > 0 else 0.0
    close_position = _close_position(latest)
    positive_bar_ratio_12 = _positive_bar_ratio(closes, 12)
    ma5 = _mean(closes[-5:])
    ma13 = _mean(closes[-13:])
    ma_alignment = close > ma5 > ma13 and ma5 > _mean(closes[-8:-3])
    pullback_from_12_high = close / max(closes[-13:-1]) - 1 if max(closes[-13:-1]) > 0 else 0.0
    context = context_rows if context_rows is not None else _load_period_rows(market_cache_dir, "000001.SH", "60m")
    context_momentum_12 = _return([_float(row.get("close")) for row in context], 12) if len(context) >= 13 else 0.0
    relative_strength_12 = momentum_12 - context_momentum_12
    continuation_ok = (
        momentum_12 > 0
        and relative_strength_12 >= -0.005
        and positive_bar_ratio_12 >= 0.58
        and ma_alignment
        and pullback_from_12_high >= -0.03
    )
    group = _symbol_group(symbol)
    score = (
        float(day_strength["score"]) * 0.70
        + max(momentum_6, -0.08) * 130
        + max(momentum_12, -0.12) * 180
        + max(momentum_24, -0.18) * 80
        + min(volume_ratio, 3.0) * 5
        + close_position * 8
        + max(relative_strength_12, -0.10) * 160
        + positive_bar_ratio_12 * 18
        + (10 if ma_alignment else -8)
        + max(pullback_from_12_high, -0.08) * 140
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
        "momentum_6": round(momentum_6, 4),
        "momentum_12": round(momentum_12, 4),
        "momentum_24": round(momentum_24, 4),
        "volume_ratio_60m": round(volume_ratio, 4),
        "close_position": round(close_position, 4),
        "positive_bar_ratio_12": round(positive_bar_ratio_12, 4),
        "ma_alignment": ma_alignment,
        "pullback_from_12_high": round(pullback_from_12_high, 4),
        "context_momentum_12": round(context_momentum_12, 4),
        "relative_strength_12": round(relative_strength_12, 4),
        "continuation_ok": continuation_ok,
        "sector_sync_count": 0,
        "sector_sync_ok": False,
        "sector_momentum_12": 0.0,
        "reasons": _reasons(momentum_6, momentum_12, volume_ratio, close_position, relative_strength_12, positive_bar_ratio_12, ma_alignment, pullback_from_12_high, bool(group["is_leader"])),
        "decision": "进入60分钟超短研究池",
    }


def _load_period_rows(market_cache_dir: Path, symbol: str, period: str) -> list[dict[str, object]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []


def _sector_context(rows: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        code = str(row.get("sector_code") or "")
        if code:
            grouped.setdefault(code, []).append(row)
    output = {}
    for code, members in grouped.items():
        synced = [row for row in members if bool(row.get("continuation_ok"))]
        sector_momentum = _mean([float(row.get("momentum_12") or 0) for row in members])
        output[code] = {
            "sector_sync_count": len(synced),
            "sector_sync_ok": len(synced) >= 2 and sector_momentum > 0,
            "sector_momentum_12": round(sector_momentum, 4),
        }
    return output


def _return(values: list[float], lookback: int) -> float:
    if len(values) <= lookback or values[-lookback - 1] <= 0:
        return 0.0
    return values[-1] / values[-lookback - 1] - 1


def _close_position(row: dict[str, object]) -> float:
    high = _float(row.get("high"))
    low = _float(row.get("low"))
    close = _float(row.get("close"))
    if high <= low:
        return 0.0
    return max(0.0, min(1.0, (close - low) / (high - low)))


def _positive_bar_ratio(values: list[float], lookback: int) -> float:
    if len(values) <= lookback:
        return 0.0
    pairs = zip(values[-lookback:], values[-lookback - 1:-1])
    return sum(1 for current, previous in pairs if current > previous) / lookback


def _reasons(
    momentum_6: float,
    momentum_12: float,
    volume_ratio: float,
    close_position: float,
    relative_strength: float,
    positive_bar_ratio: float,
    ma_alignment: bool,
    pullback_from_high: float,
    is_leader: bool,
) -> list[str]:
    reasons = []
    if momentum_12 >= 0.045:
        reasons.append("60分钟趋势强")
    elif momentum_12 > 0:
        reasons.append("60分钟趋势向上")
    if momentum_6 > momentum_12 * 0.5 and momentum_6 > 0.012:
        reasons.append("近6根加速")
    if volume_ratio >= 1.5:
        reasons.append("60分钟放量")
    if close_position >= 0.68:
        reasons.append("收盘位置强")
    if relative_strength >= 0.012:
        reasons.append("强于沪指")
    if positive_bar_ratio >= 0.58:
        reasons.append("60分钟持续性强")
    if ma_alignment:
        reasons.append("60分钟均线顺排")
    if pullback_from_high >= -0.025:
        reasons.append("贴近近12根高位")
    if is_leader:
        reasons.append("板块核心股")
    return reasons or ["观察"]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
