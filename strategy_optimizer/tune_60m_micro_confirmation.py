from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.rank_multi_timeframe_early_pool import _is_market_index
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.validate_60m_micro_trigger import DEFAULT_EXIT
from strategy_optimizer.validate_60m_micro_trigger import compact_summary
from strategy_optimizer.validate_60m_micro_trigger import target_met
from strategy_optimizer.validate_60m_micro_trigger import validate_period_with_params


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune 60m confirmation after 15m micro triggers.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--lead-period", default="15m")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--max-trials", type=int, default=30)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_micro_confirmation_tuning.json")
    args = parser.parse_args()

    symbols = [symbol for symbol in research_symbols(args.themes) if not _is_market_index(symbol)]
    rows = []
    grid = confirmation_grid()[: max(args.max_trials, 0)]
    for trial, confirmation in enumerate(grid, start=1):
        result = validate_period_with_params(args.market_cache_dir, symbols, args.lead_period, args.limit, confirmation, DEFAULT_EXIT)
        rows.append({
            "trial": trial,
            **{key: value for key, value in result.items() if key not in {"symbol_rows", "sample_trades"}},
            "confirmation": confirmation,
            "target_met": target_met(result),
        })
    rows.sort(key=lambda row: (bool(row["target_met"]), float(row["average_return"]), float(row["win_rate"]), float(row["closed_trades"])), reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_micro_confirmation_tuning",
        "lead_period": args.lead_period,
        "trials": len(rows),
        "max_trials": args.max_trials,
        "best": rows[0] if rows else None,
        "target_met": [row for row in rows if bool(row["target_met"])],
        "leaderboard": rows[:50],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "trials": len(rows),
        "best": compact_summary(payload["best"]),
        "target_count": len(payload["target_met"]),
    }, ensure_ascii=False))


def confirmation_grid() -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    for confirm_window_hours in [8.0, 16.0, 24.0]:
        for min_momentum in [-0.005, 0.0, 0.005, 0.01]:
            for min_ma_bias in [-0.003, 0.0, 0.003]:
                for min_ma_gap in [-0.015, -0.005, 0.0]:
                    for min_macd in [-0.006, -0.003, 0.0]:
                        for min_lead_score in [8.0, 12.0, 16.0]:
                            rows.append({
                                "confirm_window_hours": confirm_window_hours,
                                "min_60m_momentum_pct": min_momentum,
                                "min_60m_ma13_bias_pct": min_ma_bias,
                                "min_60m_ma13_ma34_gap_pct": min_ma_gap,
                                "min_60m_macd_hist_pct": min_macd,
                                "min_lead_score": min_lead_score,
                            })
    return rows


if __name__ == "__main__":
    main()
