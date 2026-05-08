from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader
from strategy_optimizer.optimize_60m_return import _summary
from strategy_optimizer.optimize_60m_return import _symbol_strength_score
from strategy_optimizer.optimize_60m_return import _target_met
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _load_candidate
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate


def main() -> None:
    parser = argparse.ArgumentParser(description="Sweep elite pool widths for one return candidate.")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--period", choices=["30m", "60m"], default="30m")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--widths", type=str, default="6,8,10,12,15,20,30")
    parser.add_argument("--target-return", type=float, default=0.05)
    parser.add_argument("--target-win-rate", type=float, default=0.55)
    parser.add_argument("--min-closed-trades", type=float, default=4.0)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    candidate = _load_candidate(args.candidate)
    widths = [int(item.strip()) for item in args.widths.split(",") if item.strip()]
    ranked = ranked_strength_symbols(args.market_cache_dir, args.period)
    rows = sweep_pool_widths(
        candidate,
        ranked_symbols=[str(row["symbol"]) for row in ranked],
        period=args.period,
        widths=widths,
        market_cache_dir=args.market_cache_dir,
        limit=args.limit,
        target_return=args.target_return,
        target_win_rate=args.target_win_rate,
        min_closed_trades=args.min_closed_trades,
    )
    best = best_passing_pool(rows)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_elite_pool_width_sweep",
        "candidate_id": candidate.id,
        "period": args.period,
        "target_return": args.target_return,
        "target_win_rate": args.target_win_rate,
        "min_closed_trades": args.min_closed_trades,
        "rank_rule": "daily strength score from local cache",
        "best_passing_pool": best,
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / f"{args.period}_elite_pool_width_sweep.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "candidate_id": candidate.id,
        "best_width": best["width"] if best else None,
        "best_average_return": best["average_return"] if best else None,
        "best_closed_trades": best["closed_trades"] if best else None,
        "passing_widths": [row["width"] for row in rows if row["target_met"]],
    }, ensure_ascii=False))


def ranked_strength_symbols(market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR, period: str = "30m") -> list[dict[str, object]]:
    rows = []
    for symbol in _symbols_with_periods(market_cache_dir, [period]):
        score = _symbol_strength_score(market_cache_dir, symbol)
        if score is not None:
            rows.append(score)
    rows.sort(key=lambda row: float(row["score"]), reverse=True)
    return rows


def sweep_pool_widths(
    candidate: StrategyCandidate,
    *,
    ranked_symbols: list[str],
    period: str,
    widths: list[int],
    market_cache_dir: Path,
    limit: int,
    target_return: float,
    target_win_rate: float,
    min_closed_trades: float,
) -> list[dict[str, object]]:
    rows = []
    for width in sorted(set(width for width in widths if width > 0)):
        symbols = ranked_symbols[:width]
        sampled = StrategyCandidate(
            id=f"{candidate.id}_top_{width}",
            description=f"{candidate.description} / top {width} strength pool",
            strategy=candidate.strategy,
            playbook=candidate.playbook,
            periods=[period],
            symbols=symbols,
            params=candidate.params,
        )
        result = validate_candidate(sampled, _make_cached_bar_loader(symbols, period, limit), None)
        summary = _summary(
            result,
            candidate.params,
            target_return=target_return,
            target_win_rate=target_win_rate,
            min_closed_trades=min_closed_trades,
        )
        rows.append({
            "width": width,
            "symbols": symbols,
            "target_met": _target_met(summary, target_return, min_closed_trades, target_win_rate),
            "average_return": summary["average_return"],
            "closed_trades": summary["closed_trades"],
            "win_rate": summary["win_rate"],
            "case_coverage": summary["case_coverage"],
            "max_drawdown": summary["max_drawdown"],
            "average_holding_days": summary["average_holding_days"],
            "active_case_count": summary["active_case_count"],
            "case_count": summary["case_count"],
        })
    return rows


def best_passing_pool(rows: list[dict[str, object]]) -> dict[str, object] | None:
    passing = [row for row in rows if bool(row.get("target_met"))]
    if not passing:
        return None
    return max(
        passing,
        key=lambda row: (
            int(row["width"]),
            float(row["average_return"]),
            float(row["closed_trades"]),
        ),
    )


if __name__ == "__main__":
    main()
