from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.period_targets import period_target
from strategy_optimizer.rank_multi_timeframe_early_pool import rank_multi_timeframe_early_pool
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate


class _Target:
    def __init__(self, target_return: float, target_win_rate: float, min_closed_trades: float, max_holding_days: float) -> None:
        self.target_return = target_return
        self.target_win_rate = target_win_rate
        self.min_closed_trades = min_closed_trades
        self.max_holding_days = max_holding_days


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate the research-only multi-timeframe early-warning pool.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--periods", nargs="+", default=["5m", "30m", "60m", "day"])
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    pool = rank_multi_timeframe_early_pool(args.market_cache_dir, top=args.top)
    symbols = [str(row["symbol"]) for row in pool]
    rows = [
        _validate_period(period, symbols, args.market_cache_dir, args.limit)
        for period in args.periods
    ]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_multi_timeframe_early_pool_validation",
        "pool_rule": "week/day direction + best of 5m/15m stabilization + 60m confirmation",
        "pool_size": len(symbols),
        "symbols": symbols,
        "pool_rows": pool,
        "periods": rows,
    }
    output_path = args.output or args.artifacts_dir / "multi_timeframe_early_pool_validation.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "pool_size": len(symbols),
        "periods": [
            {
                "period": row["period"],
                "strategy": row["strategy"],
                "average_return": row["average_return"],
                "win_rate": row["win_rate"],
                "closed_trades": row["closed_trades"],
                "target_met": row["target_met"],
            }
            for row in rows
        ],
    }, ensure_ascii=False))


def _validate_period(period: str, symbols: list[str], market_cache_dir: Path, limit: int) -> dict[str, object]:
    candidate = _candidate_for_period(period, symbols)
    target = _target_for_period(period)
    result = validate_candidate(candidate, _local_cache_loader(market_cache_dir, limit), None)
    summary = _summary(
        result,
        candidate.params,
        target_return=target.target_return,
        target_win_rate=target.target_win_rate,
        min_closed_trades=target.min_closed_trades,
        max_holding_days=target.max_holding_days,
    )
    return {
        **{key: value for key, value in summary.items() if key != "params"},
        "target_return": target.target_return,
        "target_win_rate": target.target_win_rate,
        "min_closed_trades": target.min_closed_trades,
        "max_holding_days": target.max_holding_days,
        "target_met": _target_met(
            summary,
            target.target_return,
            target.min_closed_trades,
            target.target_win_rate,
            target.max_holding_days,
        ),
        "params": candidate.params,
        "cases": result["cases"],
    }


def _candidate_for_period(period: str, symbols: list[str]) -> StrategyCandidate:
    if period == "5m":
        return StrategyCandidate(
            id="multi_timeframe_early_5m_start",
            description="多周期早感知候选池 / 5m 企稳启动验证",
            strategy="multi_timeframe_early_5m",
            playbook="intraday_quick",
            periods=["5m"],
            symbols=symbols,
            params={
                "compression_window": 20,
                "max_compression_pct": 0.18,
                "min_momentum_6_pct": 0.0,
                "min_volume_ratio": 1.05,
                "breakout_lookback": 20,
                "min_breakout_pct": 0.0,
                "require_platform_breakout": False,
                "require_breakout_retest": True,
                "retest_lookback": 8,
                "retest_tolerance_pct": 0.012,
                "min_retest_rebound_pct": 0.004,
                "min_close_position": 0.58,
                "target_pct": 0.028,
                "stop_loss_pct": 0.014,
                "trailing_activation_pct": 0.018,
                "trailing_giveback_pct": 0.010,
                "early_failure_bars": 6,
                "early_failure_return_pct": -0.006,
                "max_hold_bars": 36,
                "entry_filters": {
                    "self_context_period": "60m",
                    "self_context_ma_window": 13,
                    "min_self_context_ma_bias_pct": 0.0,
                    "self_context_momentum_lookback": 12,
                    "min_self_context_momentum_pct": -0.02,
                    "context_ma_window": 13,
                    "min_context_ma_bias_pct": -0.002,
                    "relative_strength_lookback": 6,
                    "min_relative_strength_pct": -0.002,
                    "min_context_momentum_pct": -0.01,
                    "sector_sync_period": "5m",
                    "sector_sync_lookback": 6,
                    "min_sector_sync_count": 1,
                    "min_sector_member_momentum_pct": 0.0,
                    "min_sector_momentum_pct": -0.002,
                },
            },
        )
    if period == "30m":
        return StrategyCandidate(
            id="multi_timeframe_early_30m_short_quick",
            description="多周期早感知候选池 / 30m 超短验证",
            strategy="short_quick_v1",
            playbook="intraday_quick",
            periods=["30m"],
            symbols=symbols,
            params={
                "breakout_lookback": 12,
                "min_volume_ratio": 1.05,
                "pullback_lookback": 8,
                "pullback_ma_pct": 0.035,
                "momentum_lookback": 6,
                "min_momentum_pct": -0.004,
                "max_momentum_pct": 0.18,
                "min_macd_hist_pct": -0.006,
                "allow_soft_trend": True,
                "target_pct": 0.035,
                "stop_loss_pct": 0.018,
                "trailing_activation_pct": 0.024,
                "trailing_giveback_pct": 0.012,
                "max_hold_bars": 12,
            },
        )
    if period == "60m":
        return StrategyCandidate(
            id="multi_timeframe_early_60m_main_wave_start",
            description="多周期早感知候选池 / 60m 主升启动验证",
            strategy="main_wave_start_60m",
            playbook="intraday_quick",
            periods=["60m"],
            symbols=symbols,
            params={
                "breakout_lookback": 12,
                "compression_lookback": 6,
                "max_compression_pct": 0.16,
                "min_breakout_pct": 0.0,
                "min_volume_ratio": 0.85,
                "ma_alignment_tolerance_pct": 0.008,
                "min_ma13_slope": -0.001,
                "min_ma34_slope": -0.002,
                "min_macd_hist_pct": -0.006,
                "min_close_position": 0.52,
                "confirmation_lookback": 3,
                "retest_tolerance_pct": 0.022,
                "max_failed_retest_pct": 0.026,
                "confirmation_breakout_pct": 0.0,
                "semi_confirmation_enabled": True,
                "min_hold_above_breakout_bars": 1,
                "target_pct": 0.08,
                "stop_loss_pct": 0.018,
                "trailing_activation_pct": 0.05,
                "trailing_giveback_pct": 0.018,
                "breakeven_activation_pct": 0.03,
                "breakeven_floor_pct": 0.006,
                "early_failure_bars": 3,
                "early_failure_return_pct": -0.006,
                "early_failure_peak_pct": 0.018,
                "max_hold_bars": 10,
            },
        )
    return StrategyCandidate(
        id="multi_timeframe_early_day_main_wave_v3",
        description="多周期早感知候选池 / 日线主升验证",
        strategy="main_wave_trend_v3",
        playbook="main_wave_swing",
        periods=["day"],
        symbols=symbols,
        params={
            "pullback_window": 8,
            "volume_window": 20,
            "breakout_lookback": 36,
            "support_tolerance": 0.022,
            "reclaim_volume_multiplier": 1.0,
            "stop_loss_pct": 0.045,
            "min_quality_score": 70,
            "max_holding_days": 10.0,
            "long_ma_fast_window": 34,
            "long_ma_slow_window": 77,
            "min_setup_bars": 70,
        },
    )


def _target_for_period(period: str) -> _Target:
    if period == "5m":
        return _Target(target_return=0.025, target_win_rate=0.55, min_closed_trades=8.0, max_holding_days=2.0)
    return period_target(period)


def _local_cache_loader(market_cache_dir: Path, limit: int):
    def load(symbol: str, period: str) -> list[dict[str, Any]]:
        path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
        if not path.exists():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        rows = [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []
        return rows[-limit:]

    return load


if __name__ == "__main__":
    main()
