from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader
from strategy_optimizer.optimize_60m_return import _summary
from strategy_optimizer.optimize_60m_return import _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _load_candidate
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate
from strategy_optimizer.sweep_elite_pool import ranked_strength_symbols


def main() -> None:
    parser = argparse.ArgumentParser(description="Export today's ranked elite pool and validate one candidate on it.")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--period", choices=["30m", "60m"], default="30m")
    parser.add_argument("--width", type=int, default=12)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--target-return", type=float, default=0.05)
    parser.add_argument("--target-win-rate", type=float, default=0.55)
    parser.add_argument("--min-closed-trades", type=float, default=4.0)
    parser.add_argument("--max-holding-days", type=float, default=5.0)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    base = _load_candidate(args.candidate)
    ranked = ranked_strength_symbols(args.market_cache_dir, args.period)
    pool = ranked[:args.width]
    symbols = [str(row["symbol"]) for row in pool]
    candidate = StrategyCandidate(
        id=f"{base.id}_elite_top_{args.width}",
        description=f"{base.description} / current elite top {args.width}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=[args.period],
        symbols=symbols,
        params=base.params,
    )
    result = validate_candidate(candidate, _make_cached_bar_loader(symbols, args.period, args.limit), None)
    summary = _summary(
        result,
        base.params,
        target_return=args.target_return,
        target_win_rate=args.target_win_rate,
        min_closed_trades=args.min_closed_trades,
        max_holding_days=args.max_holding_days,
    )
    summary["target_met"] = _target_met(
        summary,
        args.target_return,
        args.min_closed_trades,
        args.target_win_rate,
        args.max_holding_days,
    )
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_dynamic_elite_pool",
        "candidate_id": base.id,
        "period": args.period,
        "width": args.width,
        "rank_rule": "daily strength score from local cache",
        "symbols": pool,
        "summary": summary,
    }
    output_path = args.output or args.artifacts_dir / f"{args.period}_elite_top_{args.width}_pool.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "candidate_id": base.id,
        "period": args.period,
        "width": args.width,
        "target_met": summary["target_met"],
        "average_return": summary["average_return"],
        "win_rate": summary["win_rate"],
        "closed_trades": summary["closed_trades"],
        "max_drawdown": summary["max_drawdown"],
        "average_holding_days": summary["average_holding_days"],
        "symbols": symbols,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
