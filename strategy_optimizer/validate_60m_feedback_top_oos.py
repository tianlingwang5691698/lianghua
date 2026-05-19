from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.validate_60m_fit_runner_oos import _cache_loader, _validate_scenario
from strategy_optimizer.validate_multi_timeframe_early_pool import _target_for_period


DEFAULT_SIMILARITY_ARTIFACT = DEFAULT_ARTIFACTS_DIR / "60m_runner_similar_symbols.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate feedback-ranked 60m runner top pool with time-split OOS checks.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--similarity-artifact", type=Path, default=DEFAULT_SIMILARITY_ARTIFACT)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--top-width", type=int, default=5)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_feedback_top_oos_validation.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    similarity = json.loads(args.similarity_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    target = _target_for_period(period)
    symbols = top_symbols_from_similarity(similarity, args.top_width)
    scenarios = [
        _validate_scenario(base, period, "feedback_top_full_reference", symbols, _cache_loader(args.market_cache_dir, args.limit, None), target),
        _validate_scenario(base, period, "feedback_top_first_70pct_time", symbols, _cache_loader(args.market_cache_dir, args.limit, (0.0, 0.7)), target),
        _validate_scenario(base, period, "feedback_top_last_30pct_oos", symbols, _cache_loader(args.market_cache_dir, args.limit, (0.7, 1.0)), target),
    ]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_feedback_top_oos_validation",
        "source": str(args.source),
        "similarity_artifact": str(args.similarity_artifact),
        "period": period,
        "top_width": args.top_width,
        "symbols": symbols,
        "selection_uses_oos_feedback": True,
        "scenarios": scenarios,
        "oos_pass": oos_pass(scenarios),
        "promotion_ready": False,
        "promotion_blocker": "Top pool was selected with OOS feedback; require future walk-forward validation before promotion.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "symbols": symbols,
        "oos_pass": payload["oos_pass"],
        "promotion_ready": payload["promotion_ready"],
        "scenarios": [_compact(row) for row in scenarios],
    }, ensure_ascii=False))


def top_symbols_from_similarity(similarity: dict[str, Any], width: int) -> list[str]:
    rows = [row for row in similarity.get("rows", []) if isinstance(row, dict)]
    return [str(row["symbol"]) for row in rows[:width] if row.get("symbol")]


def oos_pass(rows: list[dict[str, object]]) -> bool:
    by_name = {str(row["scenario"]): row for row in rows}
    return bool(
        by_name.get("feedback_top_full_reference", {}).get("target_met")
        and by_name.get("feedback_top_last_30pct_oos", {}).get("target_met")
    )


def _compact(row: dict[str, object]) -> dict[str, object]:
    return {
        "scenario": row["scenario"],
        "average_return": row["average_return"],
        "win_rate": row["win_rate"],
        "closed_trades": row["closed_trades"],
        "average_holding_days": row["average_holding_days"],
        "target_met": row["target_met"],
    }


if __name__ == "__main__":
    main()
