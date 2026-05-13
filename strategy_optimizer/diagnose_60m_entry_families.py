from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader
from strategy_optimizer.optimize_60m_return import _ultra60_symbol_pool
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnose 60m short_quick_v1 entry-family quality.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--period", choices=["60m"], default="60m")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    symbols = _diagnostic_symbols(args.market_cache_dir, args.top)
    rows = diagnose_entry_families(args.market_cache_dir, symbols=symbols, period=args.period, limit=args.limit)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_entry_family_diagnostic",
        "period": args.period,
        "symbols": symbols,
        "ranking_rule": "average_return first, then closed_trades and win_rate",
        "families": rows,
    }
    output_path = args.output or args.artifacts_dir / "60m_entry_family_diagnostic.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    best = rows[0] if rows else None
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "symbols": symbols,
        "best_family": best["family"] if best else None,
        "best_average_return": best["average_return"] if best else None,
        "best_closed_trades": best["closed_trades"] if best else None,
        "best_win_rate": best["win_rate"] if best else None,
    }, ensure_ascii=False))


def diagnose_entry_families(
    market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR,
    *,
    symbols: list[str] | None = None,
    period: str = "60m",
    limit: int = 20000,
) -> list[dict[str, object]]:
    selected = symbols or _diagnostic_symbols(market_cache_dir, 12)
    load_bars = _make_cached_bar_loader(selected, period, limit)
    rows = []
    for candidate in entry_family_candidates(selected, period=period):
        result = validate_candidate(candidate, load_bars, None)
        rows.append(_family_summary(candidate.id, result))
    rows.sort(key=lambda row: (float(row["average_return"]), float(row["closed_trades"]), float(row["win_rate"])), reverse=True)
    return rows


def entry_family_candidates(symbols: list[str], *, period: str = "60m") -> list[StrategyCandidate]:
    return [
        _candidate("breakout_continuation", symbols, period, {
            "breakout_lookback": 6,
            "retest_lookback": 0,
            "pullback_lookback": 0,
        }),
        _candidate("breakout_retest", symbols, period, {
            "breakout_lookback": 8,
            "retest_lookback": 5,
            "retest_tolerance_pct": 0.012,
            "pullback_lookback": 2,
            "pullback_ma_pct": 0.014,
        }),
        _candidate("secondary_start", symbols, period, {
            "breakout_lookback": 10,
            "retest_lookback": 0,
            "pullback_lookback": 3,
            "pullback_ma_pct": 0.024,
            "secondary_start_enabled": True,
            "secondary_start_lookback": 12,
            "secondary_pullback_pct": 0.03,
            "secondary_min_rebound_pct": 0.006,
        }),
        _candidate("pullback_reclaim", symbols, period, {
            "breakout_lookback": 12,
            "min_reclaim_pct": -0.008,
            "retest_lookback": 0,
            "pullback_lookback": 8,
            "pullback_ma_pct": 0.04,
        }),
    ]


def _candidate(family: str, symbols: list[str], period: str, overrides: dict[str, Any]) -> StrategyCandidate:
    params = {
        "quantity": 100,
        "breakout_lookback": 8,
        "min_volume_ratio": 0.95,
        "min_reclaim_pct": -0.001,
        "max_chase_pct": 0.065,
        "pullback_lookback": 0,
        "pullback_ma_pct": 0.0,
        "momentum_lookback": 5,
        "min_momentum_pct": 0.004,
        "max_momentum_pct": 0.18,
        "min_macd_hist_pct": -0.004,
        "allow_soft_trend": True,
        "retest_lookback": 0,
        "retest_tolerance_pct": 0.008,
        "secondary_start_enabled": False,
        "ignition_lookback_sessions": 0,
        "consolidation_bars": 2,
        "max_consolidation_range_pct": 0.22,
        "min_close_position": 0.52,
        "max_upper_shadow_pct": 0.034,
        "slope_bars": 2,
        "min_ma13_slope": 0.0,
        "min_ma34_slope": -0.002,
        "target_pct": 0.065,
        "intrabar_target_enabled": True,
        "stop_loss_pct": 0.022,
        "trailing_activation_pct": 0.03,
        "trailing_giveback_pct": 0.012,
        "breakeven_activation_pct": 0.018,
        "breakeven_floor_pct": 0.006,
        "momentum_exit_min_return_pct": 0.024,
        "exit_mode": "runner",
        "max_hold_bars": 8,
        "runner_min_bars": 2,
        "runner_max_hold_bars": 12,
        "entry_filters": {
            "min_trend_strength": 0.006,
            "min_volume_ratio": 0.9,
            "max_chase_pct": 0.07,
            "min_quality_score": 18,
        },
        **overrides,
    }
    return StrategyCandidate(
        id=family,
        description=f"60m entry-family diagnostic: {family}",
        strategy="short_quick_v1",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _family_summary(family: str, result: dict[str, object]) -> dict[str, object]:
    cases = [row for row in result.get("cases", []) if isinstance(row, dict)]
    count = max(len(cases), 1)
    return {
        "family": family,
        "average_return": _round(sum(float(row.get("average_return") or 0) for row in cases) / count),
        "win_rate": _round(sum(float(row.get("win_rate") or 0) for row in cases) / count),
        "closed_trades": _round(sum(float(row.get("closed_trades") or 0) for row in cases) / count),
        "profit_factor": _round(sum(float(row.get("profit_factor") or 0) for row in cases) / count),
        "max_drawdown": _round(sum(float(row.get("max_drawdown") or 0) for row in cases) / count),
        "average_holding_days": _round(sum(float(row.get("average_holding_days") or 0) for row in cases) / count),
        "qualified_cases": int(result.get("qualified_cases") or 0),
        "cases": cases,
    }


def _diagnostic_symbols(market_cache_dir: Path, top: int) -> list[str]:
    symbols = _symbols_with_periods(market_cache_dir, ["60m"])
    return _ultra60_symbol_pool(market_cache_dir, symbols)[:top]


def _round(value: float) -> float:
    return round(value, 4)


if __name__ == "__main__":
    main()
