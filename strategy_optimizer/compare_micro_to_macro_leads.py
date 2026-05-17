from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.validate_micro_to_macro_lead import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.validate_micro_to_macro_lead import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.validate_micro_to_macro_lead import validate_micro_to_macro_lead


DEFAULT_SCENARIOS = ("5m:60m", "15m:60m", "5m:day", "15m:day")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare micro-to-macro lead-lag scenarios.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--scenarios", nargs="+", default=list(DEFAULT_SCENARIOS))
    parser.add_argument("--top", type=int, default=80)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = [
        _scenario_result(args.market_cache_dir, scenario, top=args.top)
        for scenario in args.scenarios
    ]
    rows = sorted(rows, key=_rank_key, reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_micro_to_macro_lead_comparison",
        "rule": "compare lower-period anomaly lead coverage before higher-period moves",
        "best_up_scenario": rows[0]["scenario"] if rows else None,
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / "micro_to_macro_lead_comparison.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "best_up_scenario": payload["best_up_scenario"],
        "rows": [
            {
                "scenario": row["scenario"],
                "up_coverage": row["up"]["coverage"],
                "up_avg_lead_hours": row["up"]["avg_lead_hours"],
                "down_coverage": row["down"]["coverage"],
                "down_avg_lead_hours": row["down"]["avg_lead_hours"],
            }
            for row in rows
        ],
    }, ensure_ascii=False))


def _scenario_result(market_cache_dir: Path, scenario: str, *, top: int) -> dict[str, object]:
    low_period, high_period = _parse_scenario(scenario)
    params = _scenario_params(high_period)
    result = validate_micro_to_macro_lead(
        market_cache_dir,
        low_period=low_period,
        high_period=high_period,
        top=top,
        **params,
    )
    return {
        "scenario": f"{low_period}->{high_period}",
        "low_period": low_period,
        "high_period": high_period,
        **result,
    }


def _parse_scenario(value: str) -> tuple[str, str]:
    if ":" in value:
        low_period, high_period = value.split(":", 1)
    elif "->" in value:
        low_period, high_period = value.split("->", 1)
    else:
        raise ValueError(f"invalid scenario: {value}")
    return low_period.strip(), high_period.strip()


def _scenario_params(high_period: str) -> dict[str, float | int]:
    if high_period == "day":
        return {
            "high_lookback": 30,
            "high_forward_bars": 5,
            "high_move_pct": 0.06,
            "lead_lookback_hours": 24 * 10,
        }
    return {
        "high_lookback": 20,
        "high_forward_bars": 4,
        "high_move_pct": 0.035,
        "lead_lookback_hours": 24,
    }


def _rank_key(row: dict[str, object]) -> tuple[float, float, float]:
    up = row["up"] if isinstance(row.get("up"), dict) else {}
    return (
        float(up.get("coverage", 0.0)),
        float(up.get("avg_forward_return", 0.0)),
        float(up.get("avg_lead_hours", 0.0)),
    )


if __name__ == "__main__":
    main()
