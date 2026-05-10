from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from app.api.data import symbol_name

from strategy_optimizer.optimize_60m_return import _load_daily_rows
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.rank_elite_pool import _round_float
from strategy_optimizer.rank_elite_pool import _symbol_group


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank local daily ignition candidates for intraday continuation research.")
    parser.add_argument("--period", choices=["30m", "60m"], default="60m")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--lookback-days", type=int, default=5)
    parser.add_argument("--min-return", type=float, default=0.025)
    parser.add_argument("--min-volume-ratio", type=float, default=1.1)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = rank_ignition_pool(
        market_cache_dir=args.market_cache_dir,
        period=args.period,
        top=args.top,
        lookback_days=args.lookback_days,
        min_return=args.min_return,
        min_volume_ratio=args.min_volume_ratio,
    )
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_daily_ignition_pool",
        "period": args.period,
        "top": args.top,
        "lookback_days": args.lookback_days,
        "rule": "strongest recent daily candle return + volume expansion + close position",
        "min_return": args.min_return,
        "min_volume_ratio": args.min_volume_ratio,
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / f"{args.period}_daily_ignition_pool.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "count": len(rows),
        "top_symbol": rows[0]["symbol"] if rows else None,
        "top_score": rows[0]["score"] if rows else None,
    }, ensure_ascii=False))


def rank_ignition_pool(
    market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR,
    period: str = "60m",
    top: int = 20,
    lookback_days: int = 5,
    min_return: float = 0.025,
    min_volume_ratio: float = 1.1,
) -> list[dict[str, object]]:
    rows = []
    for symbol in _symbols_with_periods(market_cache_dir, [period]):
        score = ignition_score(market_cache_dir, symbol, lookback_days=lookback_days, min_return=min_return, min_volume_ratio=min_volume_ratio)
        if score is not None:
            rows.append(score)
    rows.sort(key=lambda row: float(row["score"]), reverse=True)
    return [{"rank": rank, **row} for rank, row in enumerate(rows[: max(top, 0)], start=1)]


def ignition_score(
    market_cache_dir: Path,
    symbol: str,
    *,
    lookback_days: int = 5,
    min_return: float = 0.025,
    min_volume_ratio: float = 1.1,
) -> dict[str, object] | None:
    rows = _load_daily_rows(market_cache_dir, symbol)
    if len(rows) < 8:
        return None
    candidates = [
        _ignition_score_at(rows, index, min_return=min_return, min_volume_ratio=min_volume_ratio)
        for index in range(max(5, len(rows) - max(lookback_days, 1)), len(rows))
    ]
    ranked = [row for row in candidates if row is not None]
    if not ranked:
        return None
    ranked.sort(key=lambda row: float(row["score"]), reverse=True)
    best = ranked[0]
    group = _symbol_group(symbol)
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "sector": group["name"],
        "sector_code": group["code"],
        "is_leader": group["is_leader"],
        **best,
        "score": round(float(best["score"]) + (4 if group["is_leader"] else 0), 4),
        "ignition_age_days": len(rows) - 1 - int(best["row_index"]),
        "decision": "进入启动候选池",
    }


def _ignition_score_at(
    rows: list[dict[str, object]],
    index: int,
    *,
    min_return: float,
    min_volume_ratio: float,
) -> dict[str, object] | None:
    if index < 5:
        return None
    latest = rows[index]
    previous = rows[index - 5:index]
    open_price = _float(latest.get("open"))
    high = _float(latest.get("high"))
    low = _float(latest.get("low"))
    close = _float(latest.get("close"))
    volume = _float(latest.get("volume"))
    previous_volume_avg = sum(_float(row.get("volume")) for row in previous) / max(len(previous), 1)
    if min(open_price, high, low, close, volume, previous_volume_avg) <= 0:
        return None
    day_return = close / open_price - 1
    volume_ratio = volume / previous_volume_avg
    close_position = (close - low) / (high - low) if high > low else 0.0
    if day_return < min_return or volume_ratio < min_volume_ratio or close_position < 0.58:
        return None
    score = day_return * 120 + min(volume_ratio, 4.0) * 8 + close_position * 10
    return {
        "score": round(score, 4),
        "row_index": index,
        "trade_date": str(latest.get("trade_date") or ""),
        "latest_close": _round_float(close),
        "day_return": round(day_return, 4),
        "volume_ratio": round(volume_ratio, 4),
        "close_position": round(close_position, 4),
        "reasons": _ignition_reasons(day_return, volume_ratio, close_position),
    }


def _ignition_reasons(day_return: float, volume_ratio: float, close_position: float) -> list[str]:
    reasons = []
    if day_return >= 0.07:
        reasons.append("强势长阳")
    elif day_return >= 0.04:
        reasons.append("放量中阳")
    else:
        reasons.append("启动阳线")
    if volume_ratio >= 2.0:
        reasons.append("显著放量")
    elif volume_ratio >= 1.35:
        reasons.append("量能放大")
    if close_position >= 0.8:
        reasons.append("收盘强势")
    return reasons


def _float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
