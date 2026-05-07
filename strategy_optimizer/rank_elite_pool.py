from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from app.api.data import MARKET_MONITOR_GROUPS, symbol_name

from strategy_optimizer.optimize_60m_return import _load_daily_rows
from strategy_optimizer.optimize_60m_return import _symbol_strength_score
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank and explain the local elite strength pool.")
    parser.add_argument("--period", choices=["30m", "60m"], default="30m")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = rank_elite_pool(args.market_cache_dir, args.period, args.top)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_elite_strength_pool",
        "period": args.period,
        "top": args.top,
        "rule": "daily MA20/MA60 trend + 20d momentum + 5d momentum + volume ratio",
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / f"{args.period}_elite_strength_pool.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "count": len(rows),
        "top_symbol": rows[0]["symbol"] if rows else None,
        "top_score": rows[0]["score"] if rows else None,
    }, ensure_ascii=False))


def rank_elite_pool(market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR, period: str = "30m", top: int = 12) -> list[dict[str, object]]:
    scored: list[dict[str, object]] = []
    for symbol in _symbols_with_periods(market_cache_dir, [period]):
        score = _symbol_strength_score(market_cache_dir, symbol)
        if score is None:
            continue
        scored.append(_explain_strength_row(market_cache_dir, score))
    scored.sort(key=lambda row: float(row["score"]), reverse=True)
    output = []
    for rank, row in enumerate(scored[: max(top, 0)], start=1):
        output.append({"rank": rank, **row})
    return output


def _explain_strength_row(market_cache_dir: Path, score: dict[str, object]) -> dict[str, object]:
    symbol = str(score["symbol"])
    rows = _load_daily_rows(market_cache_dir, symbol)
    latest = rows[-1] if rows else {}
    reasons = _strength_reasons(score)
    group = _symbol_group(symbol)
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "sector": group["name"],
        "sector_code": group["code"],
        "is_leader": group["is_leader"],
        "score": score["score"],
        "latest_close": _round_float(latest.get("close")),
        "momentum_20d": score["momentum_20d"],
        "momentum_5d": score["momentum_5d"],
        "volume_ratio": score["volume_ratio"],
        "reasons": reasons,
        "decision": "入选 elite 候选池" if reasons else "观察",
    }


def _strength_reasons(score: dict[str, object]) -> list[str]:
    momentum_20d = float(score.get("momentum_20d") or 0)
    momentum_5d = float(score.get("momentum_5d") or 0)
    volume_ratio = float(score.get("volume_ratio") or 0)
    reasons = []
    if momentum_20d >= 0.3:
        reasons.append("20日动量强")
    elif momentum_20d > 0:
        reasons.append("20日趋势向上")
    if momentum_5d >= 0.08:
        reasons.append("5日加速")
    elif momentum_5d < 0:
        reasons.append("短线回踩")
    if volume_ratio >= 1.8:
        reasons.append("明显放量")
    elif volume_ratio >= 1.1:
        reasons.append("量能温和放大")
    return reasons


def _symbol_group(symbol: str) -> dict[str, object]:
    for group in MARKET_MONITOR_GROUPS:
        symbols = [str(item) for item in group.get("symbols", [])]
        if symbol in symbols:
            return {
                "name": str(group.get("name") or ""),
                "code": str(group.get("code") or ""),
                "is_leader": symbol in [str(item) for item in group.get("leaders", [])],
            }
    return {"name": "", "code": "", "is_leader": False}


def _round_float(value: Any) -> float:
    try:
        return round(float(value or 0), 4)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
