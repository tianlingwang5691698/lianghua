from __future__ import annotations

import random

from packages.strategies.multi_timeframe_early_5m import multi_timeframe_early_5m_signals
from strategy_optimizer.search_strategy_candidates import _symbol_from_cache_name
from strategy_optimizer.search_strategy_candidates import _best_by_period
from strategy_optimizer.search_strategy_candidates import _make_research_provider
from strategy_optimizer.search_strategy_candidates import _return_leader_by_period
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.search_strategy_candidates import _with_random_symbols
from strategy_optimizer.optimize_60m_return import _objective_score
from strategy_optimizer.optimize_60m_return import _entry_shape_space
from strategy_optimizer.optimize_60m_return import _entry_filter_space
from strategy_optimizer.optimize_60m_return import _build_candidate
from strategy_optimizer.optimize_60m_return import _make_cached_bar_loader
from strategy_optimizer.optimize_60m_return import _sample_symbols
from strategy_optimizer.optimize_60m_return import _search_spaces
from strategy_optimizer.optimize_60m_return import _setup_space
from strategy_optimizer.optimize_60m_return import _elite_symbol_pool
from strategy_optimizer.optimize_60m_return import _ignition_symbol_pool
from strategy_optimizer.optimize_60m_return import _strong_symbol_pool
from strategy_optimizer.optimize_60m_return import _target_met
from strategy_optimizer.optimize_60m_return import _daily60_symbol_pool
from strategy_optimizer.optimize_60m_return import _daily60_relative_symbol_pool
from strategy_optimizer.optimize_60m_return import _daily60_relative_sync_symbol_pool
from strategy_optimizer.optimize_60m_return import _daily60_relative_focus_symbol_pool
from strategy_optimizer.optimize_60m_return import _daily60_relative_wide_symbol_pool
from strategy_optimizer.optimize_60m_return import _ultra60_symbol_pool
from strategy_optimizer.optimize_60m_return import _mainwave60_symbol_pool
from strategy_optimizer.period_targets import period_target
from strategy_optimizer.rank_elite_pool import _strength_reasons
from strategy_optimizer.rank_elite_pool import _symbol_group
from strategy_optimizer.rank_elite_pool import rank_elite_pool
from strategy_optimizer.rank_ignition_pool import ignition_score
from strategy_optimizer.rank_ignition_pool import rank_ignition_pool
from strategy_optimizer.rank_60m_pool import rank_60m_pool, score_60m_symbol
from strategy_optimizer.rank_60m_main_wave_pool import _lead_warning_score
from strategy_optimizer.rank_60m_main_wave_pool import rank_60m_main_wave_pool, score_60m_main_wave_symbol
from strategy_optimizer.rank_multi_timeframe_early_pool import rank_multi_timeframe_early_pool
from strategy_optimizer.rank_multi_timeframe_early_pool import _is_market_index
from strategy_optimizer.rank_multi_timeframe_early_pool import score_multi_timeframe_symbol
from strategy_optimizer.warm_multi_timeframe_cache import cache_coverage
from strategy_optimizer.sweep_elite_pool import best_passing_pool
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.validate_return_candidate import _aggregate_runs
from strategy_optimizer.validate_multi_timeframe_early_pool import _candidate_for_period
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader
from strategy_optimizer.tune_5m_exit_payoff import _exit_param_grid
from strategy_optimizer.tune_60m_entry_confirmation import _entry_confirmation_grid
from strategy_optimizer.tune_60m_protective_exit import _protective_grid
from strategy_optimizer.tune_60m_sector_strength_pool import rank_sector_strength_pool
from strategy_optimizer.classify_60m_symbol_fit import DEFAULT_OUTPUT as RUNNER_FIT_CLASSIFICATION_OUTPUT
from strategy_optimizer.classify_60m_symbol_fit import DEFAULT_SOURCE as RUNNER_FIT_CLASSIFICATION_SOURCE
from strategy_optimizer.classify_60m_symbol_fit import fit_label
from strategy_optimizer.filter_60m_runner_robust_symbols import candidate_symbols as runner_robust_candidate_symbols
from strategy_optimizer.filter_60m_runner_robust_symbols import promotion_ready as runner_robust_promotion_ready
from strategy_optimizer.filter_60m_runner_robust_symbols import robust_symbol_passes
from strategy_optimizer.rank_60m_runner_similar_symbols import average_features as runner_average_features
from strategy_optimizer.rank_60m_runner_similar_symbols import combined_score as runner_combined_score
from strategy_optimizer.rank_60m_runner_similar_symbols import feedback_score as runner_feedback_score
from strategy_optimizer.rank_60m_runner_similar_symbols import similarity_score as runner_similarity_score
from strategy_optimizer.tune_60m_fit_runner_exit import _runner_grid
from strategy_optimizer.tune_60m_15m_lead_filter import _lead_filter_grid
from strategy_optimizer.tune_60m_multitimeframe_pool import _param_grid as _60m_param_grid
from strategy_optimizer.tune_60m_multitimeframe_pool import _positive_60m_symbols
from strategy_optimizer.compare_micro_to_macro_leads import _parse_scenario
from strategy_optimizer.compare_micro_to_macro_leads import _rank_key
from strategy_optimizer.compare_micro_to_macro_leads import _scenario_params
from strategy_optimizer.validate_micro_to_macro_lead import validate_micro_to_macro_lead
from strategy_optimizer.validate_60m_15m_weighted_pool import best_pool_result
from strategy_optimizer.validate_60m_fit_compatible_pool import compatible_pool_groups
from strategy_optimizer.validate_60m_fit_lead_intersection import intersection_groups
from strategy_optimizer.validate_60m_fit_runner_oos import DEFAULT_FIT_ARTIFACT as RUNNER_OOS_FIT_ARTIFACT
from strategy_optimizer.validate_60m_fit_runner_oos import fit_symbols_from_artifact
from strategy_optimizer.validate_60m_fit_runner_oos import split_rows_by_fraction
from strategy_optimizer.validate_60m_feedback_top_oos import oos_pass as feedback_top_oos_pass
from strategy_optimizer.validate_60m_feedback_top_oos import top_symbols_from_similarity
from strategy_optimizer.validate_60m_walk_forward_pool import _compact_metrics as walk_forward_compact_metrics
from strategy_optimizer.validate_60m_walk_forward_pool import parse_rolling_windows
from strategy_optimizer.validate_60m_walk_forward_pool import summarize_rolling_validations
from strategy_optimizer.validate_60m_micro_trigger import compact_summary as micro_trigger_compact_summary
from strategy_optimizer.validate_60m_micro_trigger import DEFAULT_CONFIRMATION as MICRO_TRIGGER_DEFAULT_CONFIRMATION
from strategy_optimizer.validate_60m_micro_trigger import lead_event_score as micro_trigger_lead_event_score
from strategy_optimizer.validate_60m_micro_trigger import macd_hist as micro_trigger_macd_hist
from strategy_optimizer.validate_60m_micro_trigger import next_confirmed_60m_index as micro_trigger_next_confirmed_60m_index
from strategy_optimizer.validate_60m_micro_trigger import sma_series as micro_trigger_sma_series
from strategy_optimizer.validate_60m_micro_trigger import summarize_trades as micro_trigger_summarize_trades
from strategy_optimizer.tune_60m_micro_confirmation import confirmation_grid as micro_confirmation_grid
from strategy_optimizer.diagnose_60m_entry_families import entry_family_candidates
from strategy_optimizer.diagnose_60m_entry_families import _family_summary
from strategy_optimizer.diagnose_60m_main_wave_gates import MainWaveGateParams
from strategy_optimizer.diagnose_60m_main_wave_gates import diagnose_main_wave_gates
from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.diagnose_60m_return_distribution import summarize_trade_paths
from strategy_optimizer.strategy_validator import _apply_entry_filters
from strategy_optimizer.strategy_validator import _period_params
from strategy_optimizer.strategy_validator import _strategy_params
from strategy_optimizer.strategy_validator import is_qualified
from strategy_optimizer.strategy_validator import strategy_score
from strategy_optimizer.strategy_validator import validate_candidate


def test_strategy_score_penalizes_long_holding_for_intraday() -> None:
    fast = {
        "closed_trades": 10,
        "average_return": 0.01,
        "profit_factor": 1.5,
        "win_rate": 0.6,
        "max_drawdown": 0.03,
        "average_holding_days": 1.0,
    }
    slow = {**fast, "average_holding_days": 8.0}

    assert strategy_score(fast, period="30m", playbook="intraday_quick") > strategy_score(
        slow,
        period="30m",
        playbook="intraday_quick",
    )


def test_is_qualified_requires_positive_return_and_enough_trades() -> None:
    metrics = {
        "closed_trades": 10,
        "average_return": 0.01,
        "max_drawdown": 0.03,
        "average_holding_days": 1.0,
    }

    assert is_qualified(metrics, "30m", "intraday_quick") is True
    assert is_qualified({**metrics, "closed_trades": 2}, "30m", "intraday_quick") is False
    assert is_qualified({**metrics, "average_return": -0.01}, "30m", "intraday_quick") is False


def test_multi_timeframe_early_5m_emits_paired_trade() -> None:
    prices = [10.0] * 35 + [9.96, 9.97, 9.98, 10.0, 10.03, 10.07, 10.12, 10.18, 10.22, 10.30, 10.42, 10.58, 10.70]
    rows = [
        {
            "symbol": "688256.SH",
            "trade_date": f"2026-05-15 09:{30 + index:02d}:00",
            "open": price * 0.998,
            "high": price * 1.002,
            "low": price * 0.99,
            "close": price,
            "volume": 1200 + index * 10,
        }
        for index, price in enumerate(prices)
    ]

    signals = multi_timeframe_early_5m_signals(rows, target_pct=0.015, max_hold_bars=8)

    assert [signal.side.value for signal in signals] == ["buy", "sell"]
    assert signals[0].quality_label == "5m_early_start"


def test_multi_timeframe_early_5m_can_require_platform_breakout() -> None:
    prices = [10.0] * 35 + [9.96, 9.97, 9.98, 10.0, 10.03, 10.07, 10.12, 10.18, 10.22, 10.30, 10.42, 10.58, 10.70]
    rows = [
        {
            "symbol": "688256.SH",
            "trade_date": f"2026-05-15 10:{index:02d}:00",
            "open": price * 0.998,
            "high": price * 1.002,
            "low": price * 0.99,
            "close": price,
            "volume": 1200 + index * 20,
        }
        for index, price in enumerate(prices)
    ]
    blocked_rows = [{**row, "high": max(float(row["high"]), 10.8)} for row in rows]

    blocked = multi_timeframe_early_5m_signals(blocked_rows, require_platform_breakout=True, min_volume_ratio=1.0)
    passed = multi_timeframe_early_5m_signals(rows, require_platform_breakout=True, min_volume_ratio=1.0, target_pct=0.015)

    assert blocked == []
    assert [signal.side.value for signal in passed] == ["buy", "sell"]


def test_multi_timeframe_early_5m_can_require_breakout_retest() -> None:
    prices = [10.0] * 35 + [10.02, 10.04, 10.08, 10.14, 10.22, 10.36, 10.28, 10.24, 10.31, 10.42, 10.55]
    rows = [
        {
            "symbol": "688256.SH",
            "trade_date": f"2026-05-15 11:{index:02d}:00",
            "open": price * 0.998,
            "high": price * 1.002,
            "low": price * 0.992,
            "close": price,
            "volume": 1400 + index * 20,
        }
        for index, price in enumerate(prices)
    ]

    no_retest = multi_timeframe_early_5m_signals(rows[:42], require_breakout_retest=True, min_volume_ratio=1.0)
    retest = multi_timeframe_early_5m_signals(
        rows,
        require_breakout_retest=True,
        min_volume_ratio=1.0,
        min_retest_rebound_pct=0.004,
        target_pct=0.012,
    )

    assert no_retest == []
    assert [signal.side.value for signal in retest] == ["buy", "sell"]


def test_multi_timeframe_validation_includes_5m_strategy() -> None:
    candidate = _candidate_for_period("5m", ["688256.SH"])

    assert candidate.strategy == "multi_timeframe_early_5m"
    assert candidate.periods == ["5m"]


def test_micro_to_macro_lead_matches_low_period_before_high_breakout(tmp_path) -> None:
    symbol = "300750.SZ"
    low_rows = []
    start = __import__("datetime").datetime(2026, 5, 11, 9, 30)
    prices = [10.0] * 34 + [9.96, 9.98, 10.0, 10.04, 10.09, 10.16, 10.24, 10.35, 10.48, 10.62]
    for index, close in enumerate(prices):
        time = start + __import__("datetime").timedelta(minutes=5 * index)
        low_rows.append({
            "symbol": symbol,
            "trade_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "open": close * 0.995,
            "high": close * 1.004,
            "low": close * 0.992,
            "close": close,
            "volume": 1800 + index * 10,
        })
    high_prices = [10.0] * 22 + [10.08, 10.18, 10.35, 10.62, 10.95, 11.24]
    high_rows = []
    high_start = __import__("datetime").datetime(2026, 5, 11, 10, 30)
    for index, close in enumerate(high_prices):
        time = high_start + __import__("datetime").timedelta(hours=index)
        high_rows.append({
            "symbol": symbol,
            "trade_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "open": close * 0.995,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": 2000,
        })
    (tmp_path / f"{symbol.replace('.', '_')}_5m.json").write_text(json_dumps(low_rows), encoding="utf-8")
    (tmp_path / f"{symbol.replace('.', '_')}_60m.json").write_text(json_dumps(high_rows), encoding="utf-8")

    result = validate_micro_to_macro_lead(
        tmp_path,
        low_period="5m",
        high_period="60m",
        high_lookback=20,
        high_forward_bars=3,
        high_move_pct=0.03,
        lead_lookback_hours=24,
    )

    assert result["up"]["matched"] >= 1
    assert result["up"]["coverage"] > 0
    assert result["up"]["avg_lead_hours"] > 0


def test_micro_to_macro_comparison_ranks_best_up_coverage() -> None:
    weak = {"scenario": "5m->60m", "up": {"coverage": 0.1, "avg_forward_return": 0.05, "avg_lead_hours": 1.0}}
    strong = {"scenario": "15m->60m", "up": {"coverage": 0.3, "avg_forward_return": 0.04, "avg_lead_hours": 2.0}}

    assert sorted([weak, strong], key=_rank_key, reverse=True)[0]["scenario"] == "15m->60m"
    assert _parse_scenario("15m:day") == ("15m", "day")
    assert _scenario_params("day")["lead_lookback_hours"] > _scenario_params("60m")["lead_lookback_hours"]


def test_5m_exit_payoff_grid_contains_fast_exit_parameters() -> None:
    rows = _exit_param_grid()

    assert rows
    assert any(row["target_pct"] == 0.012 and row["stop_loss_pct"] == 0.006 for row in rows)
    assert all("max_hold_bars" in row for row in rows)


def test_60m_focus_pool_uses_positive_cases_first() -> None:
    result = {
        "cases": [
            {"symbol": "A", "average_return": -0.01, "win_rate": 0.0, "closed_trades": 2},
            {"symbol": "B", "average_return": 0.03, "win_rate": 0.6, "closed_trades": 3},
            {"symbol": "C", "average_return": 0.05, "win_rate": 0.4, "closed_trades": 1},
        ]
    }

    assert _positive_60m_symbols(result, max_symbols=2) == ["C", "B"]


def test_60m_multitimeframe_grid_contains_main_wave_params() -> None:
    rows = _60m_param_grid()

    assert rows
    assert all("breakout_lookback" in row and "target_pct" in row for row in rows)


def test_60m_protective_exit_grid_contains_profit_protection() -> None:
    rows = _protective_grid()

    assert rows
    assert any("breakeven_activation_pct" in row for row in rows)
    assert any("profit_lock_activation_pct" in row for row in rows)


def test_60m_entry_confirmation_grid_contains_retest_rebound() -> None:
    rows = _entry_confirmation_grid()

    assert rows
    assert any("min_retest_rebound_pct" in row for row in rows)


def test_60m_sector_strength_pool_keeps_synced_sector(tmp_path) -> None:
    for symbol, step in [("300750.SZ", 0.08), ("002594.SZ", 0.07), ("000625.SZ", 0.06)]:
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=2000)
        _write_60m_cache(tmp_path, symbol, start=10.0, step=step, last_volume=2200)

    rows = rank_sector_strength_pool(tmp_path, themes=["ev"], top=3)

    assert len(rows) == 3
    assert rows[0]["sector_sync_count"] >= 2
    assert rows[0]["decision"] == "进入60分钟板块强度研究池"


def test_60m_symbol_fit_classifier_labels_rows() -> None:
    assert fit_label(trades=8, average_return=0.033, win_rate=0.875, max_drawdown=0.008) == "fit"
    assert fit_label(trades=1, average_return=0.02, win_rate=1.0, max_drawdown=0.0) == "watch"
    assert fit_label(trades=3, average_return=-0.01, win_rate=0.0, max_drawdown=0.02) == "reject"


def test_60m_fit_runner_grid_contains_high_targets() -> None:
    rows = _runner_grid()

    assert rows
    assert max(float(row.get("target_pct") or 0) for row in rows) >= 0.12
    assert max(int(row.get("max_hold_bars") or 0) for row in rows) >= 20


def test_60m_15m_lead_filter_grid_uses_15m_context() -> None:
    rows = _lead_filter_grid()

    assert rows
    assert all(row["lead_context_period"] == "15m" for row in rows)
    assert max(float(row["lead_context_lookback_hours"]) for row in rows) >= 24


def test_60m_15m_weighted_pool_prefers_target_then_return() -> None:
    rows = [
        {"width": 3, "target_met": False, "average_return": 0.2, "win_rate": 1.0, "closed_trades": 1},
        {"width": 6, "target_met": True, "average_return": 0.06, "win_rate": 0.7, "closed_trades": 4},
    ]

    assert best_pool_result(rows)["width"] == 6


def test_60m_fit_lead_intersection_keeps_ranked_lead_symbols() -> None:
    fit_artifact = {
        "fit_symbols": ["A.SZ"],
        "watch_symbols": ["A.SZ", "B.SZ", "C.SZ"],
    }
    pool = [
        {"symbol": "B.SZ", "lead_15m_ok": True},
        {"symbol": "A.SZ", "lead_15m_ok": True},
        {"symbol": "C.SZ", "lead_15m_ok": False},
    ]

    result = intersection_groups(fit_artifact, pool)

    assert result["fit_and_15m_lead"] == ["A.SZ"]
    assert result["watch_and_15m_lead"] == ["B.SZ", "A.SZ"]


def test_60m_fit_runner_oos_splits_rows_by_fraction() -> None:
    rows = [{"close": index} for index in range(10)]

    assert split_rows_by_fraction(rows, (0.0, 0.7)) == rows[:7]
    assert split_rows_by_fraction(rows, (0.7, 1.0)) == rows[7:]


def test_60m_runner_oos_uses_runner_fit_artifact_symbols() -> None:
    base = StrategyCandidate(
        id="base",
        description="base",
        strategy="main_wave_start_60m",
        playbook="intraday_quick",
        periods=["60m"],
        symbols=["OLD"],
        params={},
    )

    symbols = fit_symbols_from_artifact({"fit_symbols": ["NEW1", "NEW2"]}, {"symbols": ["OLD"]}, base)

    assert RUNNER_OOS_FIT_ARTIFACT.name == "60m_runner_symbol_fit_classification.json"
    assert symbols == ["NEW1", "NEW2"]


def test_60m_return_optimizer_prioritizes_positive_return() -> None:
    positive = _objective_score(
        average_return=0.012,
        profit_factor=1.2,
        win_rate=0.45,
        max_drawdown=0.04,
        average_holding_days=2.0,
        closed_trades=6,
        qualified_cases=4,
    )
    negative = _objective_score(
        average_return=-0.002,
        profit_factor=1.6,
        win_rate=0.55,
        max_drawdown=0.03,
        average_holding_days=2.0,
        closed_trades=6,
        qualified_cases=4,
    )

    assert positive > negative


def test_60m_return_optimizer_penalizes_sparse_high_return() -> None:
    sparse = _objective_score(
        average_return=0.11,
        profit_factor=0.1,
        win_rate=1.0,
        max_drawdown=0.0,
        average_holding_days=3.0,
        closed_trades=0.125,
        coverage=0.125,
        qualified_cases=0,
        target_return=0.065,
        target_win_rate=0.58,
        min_closed_trades=2,
        max_holding_days=6,
    )
    covered = _objective_score(
        average_return=0.03,
        profit_factor=1.0,
        win_rate=0.62,
        max_drawdown=0.03,
        average_holding_days=3.0,
        closed_trades=2.0,
        coverage=0.75,
        qualified_cases=1,
        target_return=0.065,
        target_win_rate=0.58,
        min_closed_trades=2,
        max_holding_days=6,
    )

    assert covered > sparse


def test_60m_return_optimizer_prefers_min_sample_near_target_over_sparse_return() -> None:
    sparse_high = _objective_score(
        average_return=0.0526,
        profit_factor=0.2,
        win_rate=0.66,
        max_drawdown=0.027,
        average_holding_days=4.1,
        closed_trades=1.625,
        coverage=0.625,
        qualified_cases=0,
        target_return=0.065,
        target_win_rate=0.58,
        min_closed_trades=2,
        max_holding_days=6,
    )
    sampled_near = _objective_score(
        average_return=0.050,
        profit_factor=1.2,
        win_rate=0.61,
        max_drawdown=0.03,
        average_holding_days=3.2,
        closed_trades=2.05,
        coverage=0.70,
        qualified_cases=1,
        target_return=0.065,
        target_win_rate=0.58,
        min_closed_trades=2,
        max_holding_days=6,
    )

    assert sampled_near > sparse_high


def test_60m_return_optimizer_caps_profit_factor_outliers() -> None:
    outlier = _objective_score(
        average_return=0.01,
        profit_factor=80.0,
        win_rate=0.45,
        max_drawdown=0.04,
        average_holding_days=3.0,
        closed_trades=5.0,
        coverage=1.0,
        qualified_cases=0,
        target_return=0.065,
        target_win_rate=0.58,
        min_closed_trades=2,
        max_holding_days=6,
    )
    normal = _objective_score(
        average_return=0.012,
        profit_factor=4.0,
        win_rate=0.45,
        max_drawdown=0.04,
        average_holding_days=3.0,
        closed_trades=5.0,
        coverage=1.0,
        qualified_cases=0,
        target_return=0.065,
        target_win_rate=0.58,
        min_closed_trades=2,
        max_holding_days=6,
    )

    assert normal > outlier


def test_60m_high_return_target_requires_return_and_sample() -> None:
    assert _target_met({"average_return": 0.081, "closed_trades": 6, "win_rate": 0.56}, 0.08, 5, 0.55) is True
    assert _target_met({"average_return": 0.081, "closed_trades": 2, "win_rate": 0.8}, 0.08, 5, 0.55) is False
    assert _target_met({"average_return": 0.02, "closed_trades": 8, "win_rate": 0.8}, 0.08, 5, 0.55) is False
    assert _target_met({"average_return": 0.081, "closed_trades": 8, "win_rate": 0.4}, 0.08, 5, 0.55) is False


def test_period_targets_require_60m_and_day_above_30m() -> None:
    assert period_target("60m").target_return > period_target("30m").target_return
    assert period_target("day").target_return > period_target("60m").target_return
    assert period_target("day").max_holding_days <= 10.0


def test_high_return_target_rejects_overlong_holding() -> None:
    assert _target_met(
        {"average_return": 0.09, "closed_trades": 5, "win_rate": 0.7, "average_holding_days": 11.0},
        0.08,
        3,
        0.6,
        10.0,
    ) is False


def test_validate_candidate_returns_rankable_payload() -> None:
    candidate = StrategyCandidate(
        id="empty_case",
        description="empty test",
        strategy="main_wave_trend_v2",
        playbook="main_wave_swing",
        periods=["day"],
        symbols=["000001.SZ"],
        params={},
    )

    result = validate_candidate(candidate, lambda _symbol, _period: [])

    assert result["candidate_id"] == "empty_case"
    assert result["average_score"] < 0
    assert len(result["cases"]) == 1


def test_validate_candidate_adds_research_bonus_without_changing_strategy_logic() -> None:
    candidate = StrategyCandidate(
        id="research_case",
        description="research test",
        strategy="main_wave_trend_v2",
        playbook="main_wave_swing",
        periods=["day"],
        symbols=["300750.SZ"],
        params={},
    )

    result = validate_candidate(
        candidate,
        lambda _symbol, _period: [],
        lambda _candidate, _symbol, _period, _metrics: {
            "research_score": 75.0,
            "rating": "强关注",
            "components": {"sector": 80.0},
        },
    )

    row = result["cases"][0]
    assert row["research_score"] == 75.0
    assert row["research_bonus"] == 2.0
    assert row["score"] == row["technical_score"] + row["research_bonus"]


def test_entry_filters_keep_only_structurally_valid_trade_pairs() -> None:
    bars = [
        {"trade_date": f"2026-01-{day:02d}", "close": 10 + day * 0.01, "volume": 1000}
        for day in range(1, 90)
    ]
    bars[80] = {"trade_date": "2026-01-81", "close": 12.0, "volume": 1800}
    bars[84] = {"trade_date": "2026-01-85", "close": 11.0, "volume": 600}
    signals = [
        {"time": "2026-01-81", "side": "buy", "price": 12.0},
        {"time": "2026-01-82", "side": "sell", "price": 12.4},
        {"time": "2026-01-85", "side": "buy", "price": 11.0},
        {"time": "2026-01-86", "side": "sell", "price": 11.2},
    ]

    result = _apply_entry_filters(signals, bars, {"min_trend_strength": 0.02, "min_volume_ratio": 1.1})

    assert result["summary"]["rejected_buys"] == 1
    assert [row["time"] for row in result["signals"]] == ["2026-01-81", "2026-01-82"]


def test_entry_filters_require_symbol_relative_strength_over_context() -> None:
    bars = [
        {"trade_date": f"2026-01-{day:02d}", "close": 10 + day * 0.02, "volume": 1000}
        for day in range(1, 30)
    ]
    context = [
        {"trade_date": f"2026-01-{day:02d}", "close": 10 + day * 0.01, "volume": 1000}
        for day in range(1, 30)
    ]
    signals = [
        {"time": "2026-01-20", "side": "buy", "price": 10.4},
        {"time": "2026-01-21", "side": "sell", "price": 10.8},
    ]

    passed = _apply_entry_filters(
        signals,
        bars,
        {"relative_strength_lookback": 6, "min_relative_strength_pct": 0.003, "min_context_momentum_pct": -0.01},
        context,
    )
    failed = _apply_entry_filters(
        signals,
        bars,
        {"relative_strength_lookback": 6, "min_relative_strength_pct": 0.08, "min_context_momentum_pct": -0.01},
        context,
    )

    assert len(passed["signals"]) == 2
    assert failed["signals"] == []


def test_entry_filters_require_market_context_regime_when_configured() -> None:
    bars = [
        {"trade_date": f"2026-02-{day:02d}", "close": 10 + day * 0.02, "volume": 1000}
        for day in range(1, 30)
    ]
    weak_context = [
        {"trade_date": f"2026-02-{day:02d}", "close": 12 - day * 0.03, "volume": 1000}
        for day in range(1, 30)
    ]
    strong_context = [
        {"trade_date": f"2026-02-{day:02d}", "close": 10 + day * 0.03, "volume": 1000}
        for day in range(1, 30)
    ]
    signals = [
        {"time": "2026-02-22", "side": "buy", "price": 10.44},
        {"time": "2026-02-23", "side": "sell", "price": 10.8},
    ]
    filters = {"context_ma_window": 13, "min_context_ma_bias_pct": 0.0}

    assert _apply_entry_filters(signals, bars, filters, weak_context)["signals"] == []
    assert len(_apply_entry_filters(signals, bars, filters, strong_context)["signals"]) == 2


def test_entry_filters_require_self_higher_period_context_when_configured() -> None:
    bars = [
        {"trade_date": f"2026-02-01 09:{30 + minute:02d}:00", "close": 10 + minute * 0.01, "volume": 1000}
        for minute in range(10)
    ]
    weak_self_context = [
        {"trade_date": f"2026-02-01 {hour:02d}:00:00", "close": 12 - hour * 0.05, "volume": 1000}
        for hour in range(7, 16)
    ]
    strong_self_context = [
        {"trade_date": f"2026-02-01 {hour:02d}:00:00", "close": 10 + hour * 0.08, "volume": 1000}
        for hour in range(7, 16)
    ]
    signals = [
        {"time": "2026-02-01 09:35:00", "side": "buy", "price": 10.05},
        {"time": "2026-02-01 09:36:00", "side": "sell", "price": 10.18},
    ]
    filters = {
        "self_context_ma_window": 3,
        "min_self_context_ma_bias_pct": 0.0,
        "self_context_momentum_lookback": 2,
        "min_self_context_momentum_pct": -0.02,
    }

    assert _apply_entry_filters(signals, bars, filters, None, weak_self_context)["signals"] == []
    assert len(_apply_entry_filters(signals, bars, filters, None, strong_self_context)["signals"]) == 2


def test_entry_filters_require_sector_sync_when_configured() -> None:
    bars = [
        {"trade_date": f"2026-02-01 09:{30 + minute:02d}:00", "close": 10 + minute * 0.01, "volume": 1000}
        for minute in range(10)
    ]
    weak_peer = [
        {"trade_date": f"2026-02-01 09:{30 + minute:02d}:00", "close": 10 - minute * 0.01, "volume": 1000}
        for minute in range(10)
    ]
    strong_peer = [
        {"trade_date": f"2026-02-01 09:{30 + minute:02d}:00", "close": 10 + minute * 0.03, "volume": 1000}
        for minute in range(10)
    ]
    signals = [
        {"time": "2026-02-01 09:38:00", "side": "buy", "price": 10.08},
        {"time": "2026-02-01 09:39:00", "side": "sell", "price": 10.18},
    ]
    filters = {
        "sector_sync_lookback": 3,
        "min_sector_sync_count": 1,
        "min_sector_member_momentum_pct": 0.0,
        "min_sector_momentum_pct": -0.001,
    }

    assert _apply_entry_filters(signals, bars, filters, None, None, [weak_peer])["signals"] == []
    assert len(_apply_entry_filters(signals, bars, filters, None, None, [strong_peer])["signals"]) == 2


def test_entry_filters_require_lower_period_lead_context_when_configured() -> None:
    datetime_module = __import__("datetime")
    start = datetime_module.datetime(2026, 2, 1, 1, 0)
    bars = [
        {"trade_date": "2026-02-01 13:30:00", "close": 10.5, "volume": 1000},
        {"trade_date": "2026-02-01 14:30:00", "close": 10.8, "volume": 1200},
    ]
    weak_lead = [
        {
            "trade_date": (start + datetime_module.timedelta(minutes=15 * index)).strftime("%Y-%m-%d %H:%M:%S"),
            "close": 11 - index * 0.02,
            "volume": 1000,
        }
        for index in range(44)
    ]
    strong_closes = [10.0] * 34 + [9.96, 9.98, 10.01, 10.05, 10.10, 10.18, 10.27, 10.38, 10.52, 10.68]
    strong_lead = [
        {
            "trade_date": (start + datetime_module.timedelta(minutes=15 * index)).strftime("%Y-%m-%d %H:%M:%S"),
            "close": close,
            "volume": 1600 + index * 10,
        }
        for index, close in enumerate(strong_closes)
    ]
    signals = [
        {"time": "2026-02-01 14:30:00", "side": "buy", "price": 10.8},
        {"time": "2026-02-01 15:00:00", "side": "sell", "price": 11.2},
    ]
    filters = {
        "lead_context_period": "15m",
        "lead_context_lookback_hours": 8,
        "min_lead_context_score": 1,
        "min_lead_context_momentum_pct": 0.0,
    }

    assert _apply_entry_filters(signals, bars, filters, None, None, None, weak_lead)["signals"] == []
    assert len(_apply_entry_filters(signals, bars, filters, None, None, None, strong_lead)["signals"]) == 2


def test_multi_timeframe_pool_excludes_market_indices() -> None:
    assert _is_market_index("000300.SH") is True
    assert _is_market_index("688256.SH") is False


def test_strategy_params_strip_optimizer_only_entry_filters() -> None:
    assert _strategy_params({"entry_filters": {"min_volume_ratio": 1.1}, "quantity": 100}) == {"quantity": 100}


def test_candidate_params_can_override_period_defaults_for_research() -> None:
    params = {**_period_params("30m"), **_strategy_params({"max_holding_days": 5.0})}

    assert params["max_holding_days"] == 5.0


def test_strong_symbol_pool_keeps_recent_strong_daily_symbols(tmp_path) -> None:
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=3000)
    _write_day_cache(tmp_path, "000001.SZ", start=12.0, step=-0.01, last_volume=900)
    _write_day_cache(tmp_path, "600519.SH", start=20.0, step=0.01, last_volume=1100)

    result = _strong_symbol_pool(tmp_path, ["300750.SZ", "000001.SZ", "600519.SH"], min_pool_size=1)

    assert "300750.SZ" in result
    assert "000001.SZ" not in result


def test_sample_symbols_can_use_strong_filter(tmp_path) -> None:
    symbols = [("300750.SZ", 0.08), ("000001.SZ", -0.01)]
    symbols.extend((f"6005{index:02d}.SH", 0.02 + index * 0.001) for index in range(8))
    for symbol, step in symbols:
        _write_day_cache(tmp_path, symbol, start=10.0, step=step, last_volume=2500)
        (tmp_path / f"{symbol.replace('.', '_')}_30m.json").write_text("[]", encoding="utf-8")

    result = _sample_symbols(tmp_path, "30m", 10, random.Random(1), "strong")

    assert "000001.SZ" not in result


def test_elite_symbol_pool_keeps_only_top_strength_slice(tmp_path) -> None:
    symbols = []
    for index in range(20):
        symbol = f"300{index:03d}.SZ"
        symbols.append(symbol)
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.01 + index * 0.004, last_volume=1200 + index * 100)

    result = _elite_symbol_pool(tmp_path, symbols, min_pool_size=6)

    assert len(result) == 6
    assert "300019.SZ" in result
    assert "300000.SZ" not in result


def test_ignition_symbol_pool_keeps_daily_start_candidates(tmp_path) -> None:
    _write_ignition_cache(tmp_path, "300750.SZ", day_return=0.06, volume=2600)
    _write_ignition_cache(tmp_path, "000001.SZ", day_return=0.01, volume=2600)

    result = _ignition_symbol_pool(tmp_path, ["300750.SZ", "000001.SZ"], min_pool_size=1)

    assert result == ["300750.SZ"]


def test_daily60_symbol_pool_uses_daily_strength_for_60m_entries(tmp_path) -> None:
    symbols = []
    for index in range(10):
        symbol = f"300{index:03d}.SZ"
        symbols.append(symbol)
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.01 + index * 0.006, last_volume=1200 + index * 120)
        _write_60m_cache(tmp_path, symbol, start=10.0, step=0.01, last_volume=1200)

    result = _daily60_symbol_pool(tmp_path, symbols, min_pool_size=4)

    assert len(result) == 4
    assert result[0] == "300009.SZ"
    assert "300000.SZ" not in result


def test_daily60_relative_symbol_pool_ranks_relative_strength_before_entry(tmp_path) -> None:
    symbols = ["300750.SZ", "002594.SZ", "600519.SH", "000001.SH"]
    for symbol in symbols:
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=1800)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)
    _write_60m_cache(tmp_path, "002594.SZ", start=10.0, step=0.04, last_volume=2200)
    _write_60m_cache(tmp_path, "600519.SH", start=10.0, step=-0.01, last_volume=1600)
    _write_60m_cache(tmp_path, "000001.SH", start=10.0, step=0.01, last_volume=1200)

    result = _daily60_relative_symbol_pool(tmp_path, symbols, min_pool_size=2)

    assert result[0] == "300750.SZ"
    assert "600519.SH" not in result


def test_daily60_relative_wide_symbol_pool_keeps_more_ranked_symbols(tmp_path) -> None:
    symbols = ["300750.SZ", "002594.SZ", "600519.SH", "601318.SH", "000001.SH"]
    for symbol in symbols:
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=1800)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)
    _write_60m_cache(tmp_path, "002594.SZ", start=10.0, step=0.04, last_volume=2200)
    _write_60m_cache(tmp_path, "601318.SH", start=10.0, step=0.005, last_volume=1800)
    _write_60m_cache(tmp_path, "600519.SH", start=10.0, step=-0.01, last_volume=1600)
    _write_60m_cache(tmp_path, "000001.SH", start=10.0, step=0.01, last_volume=1200)

    result = _daily60_relative_wide_symbol_pool(tmp_path, symbols, min_pool_size=3)

    assert result[0] == "300750.SZ"
    assert "601318.SH" in result
    assert "600519.SH" not in result


def test_daily60_relative_focus_symbol_pool_requires_relative_pullback(tmp_path) -> None:
    symbols = ["300750.SZ", "002594.SZ", "601318.SH", "000001.SH"]
    for symbol in symbols:
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=1800)
    _write_60m_cache(tmp_path, "000001.SH", start=10.0, step=0.01, last_volume=1200)
    _write_60m_custom_cache(tmp_path, "300750.SZ", [10 + i * 0.08 for i in range(40)] + [13.2, 13.4, 13.55, 13.4, 13.2, 13.05, 13.15, 13.25], 2600)
    _write_60m_custom_cache(tmp_path, "002594.SZ", [10 + i * 0.07 for i in range(48)], 2400)
    _write_60m_custom_cache(tmp_path, "601318.SH", [10 + i * 0.005 for i in range(48)], 1800)

    result = _daily60_relative_focus_symbol_pool(tmp_path, symbols, min_pool_size=1)

    assert result == ["300750.SZ"]


def test_daily60_relative_sync_symbol_pool_requires_market_sector_and_acceleration(tmp_path) -> None:
    symbols = ["688256.SH", "002371.SZ", "002594.SZ", "000001.SH"]
    for symbol in symbols:
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=1800)
    _write_60m_cache(tmp_path, "000001.SH", start=10.0, step=0.01, last_volume=1200)
    _write_60m_custom_cache(tmp_path, "688256.SH", [10 + i * 0.02 for i in range(38)] + [10.9, 11.1, 11.35, 11.65, 11.95, 12.25, 12.6, 13.0, 13.45, 13.9], 2600)
    _write_60m_custom_cache(tmp_path, "002371.SZ", [10 + i * 0.018 for i in range(38)] + [10.75, 10.95, 11.2, 11.5, 11.82, 12.15, 12.5, 12.88, 13.25, 13.65], 2400)
    _write_60m_custom_cache(tmp_path, "002594.SZ", [10 + i * 0.003 for i in range(48)], 1800)

    result = _daily60_relative_sync_symbol_pool(tmp_path, symbols, min_pool_size=2)

    assert result == ["688256.SH", "002371.SZ"]
    assert "002594.SZ" not in result


def test_entry_filter_space_can_force_relative_strength_filters() -> None:
    result = _entry_filter_space("relative")

    assert result
    assert all("relative_strength_lookback" in row for row in result)


def test_entry_filter_space_can_force_market_regime_filters() -> None:
    result = _entry_filter_space("market")

    assert result
    assert all("context_ma_window" in row for row in result)
    assert all("min_context_ma_bias_pct" in row for row in result)


def test_entry_filter_space_can_use_loose_frequency_filters() -> None:
    result = _entry_filter_space("loose")

    assert result[0] == {}
    assert min(float(row.get("min_volume_ratio", 9)) for row in result if row) <= 0.75
    assert any("relative_strength_lookback" in row for row in result)


def test_entry_filter_space_can_use_quality_filters() -> None:
    result = _entry_filter_space("quality")

    assert result
    assert all("min_quality_score" in row for row in result)
    assert min(float(row["min_quality_score"]) for row in result) >= 18
    assert any("relative_strength_lookback" in row for row in result)


def test_entry_filter_space_can_use_mainwave_filters() -> None:
    result = _entry_filter_space("mainwave")

    assert result
    assert all("min_quality_score" not in row for row in result)
    assert min(float(row["min_volume_ratio"]) for row in result) <= 0.75
    assert max(float(row["max_chase_pct"]) for row in result) >= 0.10
    assert any("relative_strength_lookback" in row for row in result)


def test_entry_filter_space_can_use_mainwave_regime_filters() -> None:
    result = _entry_filter_space("mainwave_regime")

    assert result
    assert all("min_quality_score" not in row for row in result)
    assert all("context_ma_window" in row for row in result)
    assert all("min_context_ma_bias_pct" in row for row in result)
    assert min(float(row["min_relative_strength_pct"]) for row in result) >= 0.0
    assert min(float(row["min_context_momentum_pct"]) for row in result) >= -0.012


def test_entry_filter_space_can_use_catalyst_filters() -> None:
    result = _entry_filter_space("catalyst")

    assert result
    assert all("relative_strength_lookback" in row for row in result)
    assert all("context_ma_window" in row for row in result)
    assert min(float(row["min_relative_strength_pct"]) for row in result) >= 0.004
    assert min(float(row["min_volume_ratio"]) for row in result) >= 0.9
    assert max(float(row["max_chase_pct"]) for row in result) <= 0.095


def test_stable_2pct_profile_keeps_30m_search_research_pragmatic() -> None:
    spaces = _search_spaces("stable-2pct")
    setups = _setup_space("stable-2pct")

    assert min(spaces["target_pct"]) <= 0.035
    assert max(spaces["target_pct"]) >= 0.08
    assert spaces["intrabar_target_enabled"] == [True]
    assert "target_stop_time" in spaces["exit_mode"]
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.26


def test_high_coverage_return_profile_keeps_high_targets_with_wider_entries() -> None:
    spaces = _search_spaces("high-coverage-return")
    setups = _setup_space("high-coverage-return")

    assert min(spaces["target_pct"]) == 0.05
    assert 32 in spaces["max_hold_bars"]
    assert min(row["consolidation_bars"] for row in setups) == 2
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.34


def test_sample_high_return_profile_raises_60m_trade_frequency_search() -> None:
    spaces = _search_spaces("sample-high-return")
    setups = _setup_space("sample-high-return")

    assert 0.065 in spaces["target_pct"]
    assert spaces["intrabar_target_enabled"] == [True]
    assert min(row["consolidation_bars"] for row in setups) == 1
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.45


def test_exit_tight_profile_prioritizes_faster_60m_exits() -> None:
    spaces = _search_spaces("exit-tight")
    setups = _setup_space("exit-tight")

    assert 0.065 in spaces["target_pct"]
    assert spaces["exit_mode"] == ["managed"]
    assert max(spaces["max_hold_bars"]) == 16
    assert min(spaces["trailing_giveback_pct"]) == 0.008
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.34


def test_momentum_burst_profile_searches_stronger_60m_entries() -> None:
    spaces = _search_spaces("momentum-burst")
    entry_shape = _entry_shape_space("momentum-burst")
    setups = _setup_space("momentum-burst")

    assert min(spaces["target_pct"]) == 0.065
    assert min(entry_shape["breakout_lookback"]) == 5
    assert min(entry_shape["min_volume_ratio"]) == 1.15
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.26


def test_60m_frequency_profile_prioritizes_more_triggers() -> None:
    spaces = _search_spaces("60m-frequency")
    entry_shape = _entry_shape_space("60m-frequency")
    setups = _setup_space("60m-frequency")

    assert min(entry_shape["breakout_lookback"]) == 4
    assert min(entry_shape["min_volume_ratio"]) < 0.9
    assert min(spaces["target_pct"]) == 0.04
    assert 0 in spaces["retest_lookback"]
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.40


def test_60m_runner_exit_profile_extends_strong_trades() -> None:
    spaces = _search_spaces("60m-runner-exit")
    entry_shape = _entry_shape_space("60m-runner-exit")
    setups = _setup_space("60m-runner-exit")

    assert spaces["exit_mode"] == ["runner"]
    assert min(spaces["target_pct"]) == 0.065
    assert max(spaces["runner_max_hold_bars"]) > max(spaces["max_hold_bars"])
    assert min(entry_shape["min_volume_ratio"]) < 1.0
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.30


def test_60m_frequency_runner_profile_combines_frequency_and_runner_exits() -> None:
    spaces = _search_spaces("60m-frequency-runner")
    entry_shape = _entry_shape_space("60m-frequency-runner")
    setups = _setup_space("60m-frequency-runner")

    assert spaces["exit_mode"] == ["runner"]
    assert min(spaces["target_pct"]) == 0.05
    assert min(entry_shape["min_volume_ratio"]) < 0.9
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.40
    assert max(spaces["runner_max_hold_bars"]) > max(spaces["max_hold_bars"])


def test_60m_secondary_start_profile_enables_pullback_restart_entries() -> None:
    spaces = _search_spaces("60m-secondary-start")
    entry_shape = _entry_shape_space("60m-secondary-start")
    setups = _setup_space("60m-secondary-start")

    assert spaces["secondary_start_enabled"] == [True]
    assert min(spaces["secondary_pullback_pct"]) <= 0.02
    assert "runner" in spaces["exit_mode"]
    assert min(entry_shape["min_volume_ratio"]) < 1.0
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.34


def test_60m_pullback_reclaim_profile_focuses_on_reclaim_entries() -> None:
    spaces = _search_spaces("60m-pullback-reclaim")
    entry_shape = _entry_shape_space("60m-pullback-reclaim")
    setups = _setup_space("60m-pullback-reclaim")

    assert spaces["secondary_start_enabled"] == [False]
    assert min(spaces["pullback_lookback"]) >= 5
    assert min(spaces["pullback_ma_pct"]) >= 0.018
    assert min(entry_shape["min_volume_ratio"]) < 0.9
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.26


def test_60m_reversal_pullback_candidate_builder_uses_swing_strategy() -> None:
    candidate = _build_candidate(1, "60m", "swing_pullback_60m", ["300750.SZ"], random.Random(1), "60m-reversal-pullback", "mainwave")

    assert candidate.strategy == "swing_pullback_60m"
    assert candidate.playbook == "intraday_quick"
    assert candidate.params["reversal_confirm_enabled"] is True
    assert "reversal_volume_ratio" in candidate.params
    assert "entry_filters" in candidate.params


def test_60m_reversal_runner_searches_higher_payoff_exits() -> None:
    candidate = _build_candidate(2, "60m", "swing_pullback_60m", ["300750.SZ"], random.Random(2), "60m-reversal-runner", "mainwave")

    assert candidate.strategy == "swing_pullback_60m"
    assert candidate.params["reversal_confirm_enabled"] is True
    assert candidate.params["target_pct"] >= 0.08
    assert candidate.params["max_hold_bars"] >= 10
    assert candidate.params["daily_trend_mode"] in {"strict", "loose"}


def test_60m_reversal_balanced_runner_keeps_sample_friendly_exits() -> None:
    candidate = _build_candidate(3, "60m", "swing_pullback_60m", ["300750.SZ"], random.Random(3), "60m-reversal-balanced-runner", "mainwave")

    assert candidate.strategy == "swing_pullback_60m"
    assert candidate.params["reversal_confirm_enabled"] is True
    assert 0.065 <= candidate.params["target_pct"] <= 0.11
    assert candidate.params["max_hold_bars"] >= 8
    assert candidate.params["min_profit_after_time_pct"] <= 0.012


def test_60m_reversal_combo_enables_second_setup_family() -> None:
    candidate = _build_candidate(4, "60m", "swing_pullback_60m", ["300750.SZ"], random.Random(4), "60m-reversal-combo", "mainwave")

    assert candidate.strategy == "swing_pullback_60m"
    assert candidate.params["reclaim_entry_enabled"] is True
    assert "reclaim_lookback" in candidate.params
    assert "reclaim_volume_ratio" in candidate.params


def test_60m_volume_retest_candidate_builder_uses_new_strategy() -> None:
    candidate = _build_candidate(5, "60m", "volume_retest_60m", ["300750.SZ"], random.Random(5), "60m-volume-retest", "mainwave")

    assert candidate.strategy == "volume_retest_60m"
    assert candidate.playbook == "intraday_quick"
    assert "min_breakout_volume_ratio" in candidate.params
    assert "restart_breakout_pct" in candidate.params
    assert "min_restart_body_pct" in candidate.params
    assert "min_retest_rebound_pct" in candidate.params


def test_60m_pullback_risk_control_profile_tightens_losses() -> None:
    spaces = _search_spaces("60m-pullback-risk-control")
    entry_shape = _entry_shape_space("60m-pullback-risk-control")
    setups = _setup_space("60m-pullback-risk-control")

    assert max(spaces["stop_loss_pct"]) <= 0.014
    assert min(spaces["trailing_activation_pct"]) <= 0.014
    assert max(spaces["max_hold_bars"]) <= 8
    assert min(entry_shape["min_volume_ratio"]) < 0.9
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.26




def test_60m_main_wave_start_candidate_builder_uses_new_strategy() -> None:
    candidate = _build_candidate(1, "60m", "main_wave_start_60m", ["300750.SZ"], random.Random(1), "60m-main-wave-start", "quality")

    assert candidate.strategy == "main_wave_start_60m"
    assert candidate.playbook == "intraday_quick"
    assert "compression_lookback" in candidate.params
    assert candidate.params["target_pct"] >= 0.065


def test_60m_main_wave_start_wide_candidate_relaxes_trigger_frequency() -> None:
    candidate = _build_candidate(1, "60m", "main_wave_start_60m", ["300750.SZ"], random.Random(1), "60m-main-wave-start-wide", "quality")

    assert candidate.strategy == "main_wave_start_60m"
    assert candidate.params["min_breakout_pct"] <= 0.008
    assert candidate.params["ma_alignment_tolerance_pct"] >= 0.0
    assert candidate.params["min_close_position"] >= 0.48


def test_60m_pullback_profit_runner_profile_extends_winners() -> None:
    spaces = _search_spaces("60m-pullback-profit-runner")
    entry_shape = _entry_shape_space("60m-pullback-profit-runner")
    setups = _setup_space("60m-pullback-profit-runner")

    assert spaces["exit_mode"] == ["runner"]
    assert min(spaces["target_pct"]) >= 0.08
    assert min(spaces["trailing_activation_pct"]) >= 0.045
    assert max(spaces["runner_max_hold_bars"]) >= 20
    assert min(entry_shape["min_volume_ratio"]) < 0.9
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.26


def test_60m_entry_family_diagnostic_builds_distinct_families() -> None:
    candidates = entry_family_candidates(["300750.SZ"], period="60m")

    assert [candidate.id for candidate in candidates] == [
        "breakout_continuation",
        "breakout_retest",
        "secondary_start",
        "pullback_reclaim",
    ]
    secondary = next(candidate for candidate in candidates if candidate.id == "secondary_start")
    assert secondary.params["secondary_start_enabled"] is True
    assert all(candidate.params["exit_mode"] == "runner" for candidate in candidates)


def test_60m_entry_family_summary_aggregates_symbol_cases() -> None:
    result = {
        "qualified_cases": 1,
        "cases": [
            {"average_return": 0.02, "win_rate": 0.6, "closed_trades": 3, "profit_factor": 2.0, "max_drawdown": 0.03, "average_holding_days": 2.0},
            {"average_return": -0.01, "win_rate": 0.4, "closed_trades": 1, "profit_factor": 0.8, "max_drawdown": 0.05, "average_holding_days": 1.0},
        ],
    }

    summary = _family_summary("demo", result)

    assert summary["average_return"] == 0.005
    assert summary["closed_trades"] == 2.0
    assert summary["qualified_cases"] == 1


def test_60m_return_distribution_marks_weak_follow_through() -> None:
    result = summarize_trade_paths([
        {"return_rate": 0.01, "max_favorable_return": 0.02, "max_adverse_return": -0.01, "exit_efficiency": 0.5, "exit_reason": "time"},
        {"return_rate": -0.01, "max_favorable_return": 0.015, "max_adverse_return": -0.02, "exit_efficiency": -0.66, "exit_reason": "stop"},
    ])

    assert result["primary_diagnosis"] == "entry_has_weak_follow_through"
    assert result["no_follow_through_count"] == 2


def test_60m_return_distribution_marks_weak_follow_through_with_adverse_excursion() -> None:
    result = summarize_trade_paths([
        {"return_rate": 0.01, "max_favorable_return": 0.02, "max_adverse_return": -0.03, "exit_efficiency": 0.5, "exit_reason": "time"},
        {"return_rate": -0.01, "max_favorable_return": 0.015, "max_adverse_return": -0.04, "exit_efficiency": -0.66, "exit_reason": "stop"},
    ])

    assert result["primary_diagnosis"] == "entry_has_weak_follow_through_and_high_adverse_excursion"


def test_60m_distribution_accepts_multitimeframe_pool_artifact() -> None:
    artifact = {
        "focus_symbols": ["603986.SH"],
        "best": {
            "candidate_id": "multi_timeframe_60m_tune_0001",
            "description": "60m multi-timeframe focused sweep",
            "strategy": "main_wave_start_60m",
            "playbook": "intraday_quick",
            "params": {"target_pct": 0.065},
        },
    }

    candidate, period = candidate_from_optimizer_artifact(artifact)

    assert period == "60m"
    assert candidate.symbols == ["603986.SH"]
    assert candidate.params["target_pct"] == 0.065


def test_60m_main_wave_gate_diagnostic_counts_attrition(tmp_path) -> None:
    rows = []
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.015, base[-1] * 1.05, base[-1] * 1.10, base[-1] * 1.13]
    closes = trend + base + breakout
    for index, close in enumerate(closes):
        rows.append({
            "symbol": "300750.SZ",
            "trade_date": f"2026-03-{index // 4 + 1:02d} {9 + index % 4:02d}:30:00",
            "open": close * 0.995,
            "high": close * 1.004,
            "low": close * 0.985,
            "close": close,
            "volume": 3000 if index == len(closes) - 3 else 1000,
        })
    (tmp_path / "300750_SZ_60m.json").write_text(json_dumps(rows), encoding="utf-8")

    result = diagnose_main_wave_gates(
        tmp_path,
        symbols=["300750.SZ"],
        params=MainWaveGateParams(
            breakout_lookback=10,
            compression_lookback=8,
            max_compression_pct=0.06,
            min_breakout_pct=0.004,
            min_volume_ratio=1.2,
            min_ma13_slope=0.0,
            min_ma34_slope=0.0,
            confirmation_lookback=3,
            retest_tolerance_pct=0.035,
            max_failed_retest_pct=0.04,
            confirmation_breakout_pct=0.002,
        ),
    )

    assert result["totals"]["eligible_bars"] > 0
    assert result["totals"]["raw_breakout"] >= 1
    assert result["totals"]["entry_ok"] >= 1
    assert result["bottlenecks"][0]["from"] in {"eligible_bars", "raw_breakout", "confirmed_setup", "volume_ok", "trend_ok", "slope_ok", "macd_ok", "close_position_ok", "entry_ok"}


def test_return_optimizer_profiles_can_search_breakout_retests() -> None:
    spaces = _search_spaces("sample-high-return")

    assert 0 in spaces["retest_lookback"]
    assert max(spaces["retest_lookback"]) >= 5
    assert min(value for value in spaces["retest_tolerance_pct"] if value > 0) <= 0.008


def test_ignition_continuation_profile_searches_prior_daily_strength() -> None:
    spaces = _search_spaces("ignition-continuation")
    entry_shape = _entry_shape_space("ignition-continuation")
    setups = _setup_space("ignition-continuation")

    assert min(spaces["ignition_lookback_sessions"]) == 1
    assert max(spaces["min_ignition_return_pct"]) >= 0.07
    assert max(spaces["min_ignition_volume_ratio"]) >= 2.0
    assert min(entry_shape["breakout_lookback"]) == 6
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.34


def test_ignition_relaxed_profile_lets_pool_select_ignition() -> None:
    spaces = _search_spaces("ignition-relaxed")
    entry_shape = _entry_shape_space("ignition-relaxed")
    setups = _setup_space("ignition-relaxed")

    assert 0 in spaces["ignition_lookback_sessions"]
    assert min(entry_shape["min_volume_ratio"]) < 1.0
    assert min(spaces["target_pct"]) == 0.04
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.45


def test_ignition_quality_profile_tightens_30m_entries() -> None:
    spaces = _search_spaces("ignition-quality")
    entry_shape = _entry_shape_space("ignition-quality")
    setups = _setup_space("ignition-quality")

    assert spaces["ignition_lookback_sessions"] == [0]
    assert min(entry_shape["min_volume_ratio"]) >= 1.0
    assert min(spaces["stop_loss_pct"]) <= 0.012
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.26


def test_ignition_balanced_profile_sits_between_relaxed_and_quality() -> None:
    spaces = _search_spaces("ignition-balanced")
    entry_shape = _entry_shape_space("ignition-balanced")
    setups = _setup_space("ignition-balanced")

    assert spaces["ignition_lookback_sessions"] == [0]
    assert min(entry_shape["min_volume_ratio"]) == 0.95
    assert min(spaces["target_pct"]) == 0.05
    assert max(row["max_consolidation_range_pct"] for row in setups) == 0.34


def test_cached_bar_loader_preloads_sample_and_context_once() -> None:
    calls: list[tuple[str, str, int]] = []

    def source(*, symbol: str, period: str, limit: int) -> list[dict[str, object]]:
        calls.append((symbol, period, limit))
        return [{"symbol": symbol, "trade_date": "2026-01-01", "close": 1}]

    loader = _make_cached_bar_loader(["300750.SZ", "000001.SH"], "30m", 99, source)

    assert loader("300750.SZ", "30m")[0]["symbol"] == "300750.SZ"
    assert loader("300750.SZ", "30m")[0]["symbol"] == "300750.SZ"
    assert loader("000001.SH", "30m")[0]["symbol"] == "000001.SH"
    assert calls == [("000001.SH", "30m", 99), ("300750.SZ", "30m", 99)]


def test_return_candidate_generalization_aggregate_tracks_worst_case() -> None:
    result = _aggregate_runs([
        {"average_return": 0.03, "win_rate": 0.6, "closed_trades": 5, "case_coverage": 1, "max_drawdown": 0.03, "average_holding_days": 2},
        {"average_return": -0.01, "win_rate": 0.4, "closed_trades": 3, "case_coverage": 0.8, "max_drawdown": 0.06, "average_holding_days": 3},
    ])

    assert result["average_return"] == 0.01
    assert result["worst_average_return"] == -0.01


def test_rank_elite_pool_outputs_rank_and_reasons(tmp_path) -> None:
    for index in range(8):
        symbol = f"300{index:03d}.SZ"
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.02 + index * 0.01, last_volume=1800 + index * 100)
        (tmp_path / f"{symbol.replace('.', '_')}_30m.json").write_text("[]", encoding="utf-8")

    rows = rank_elite_pool(tmp_path, "30m", 3)

    assert [row["rank"] for row in rows] == [1, 2, 3]
    assert rows[0]["score"] >= rows[1]["score"]
    assert rows[0]["reasons"]


def test_rank_ignition_pool_outputs_daily_start_candidates(tmp_path) -> None:
    _write_ignition_cache(tmp_path, "300750.SZ", day_return=0.06, volume=2600, ignition_offset=2)
    _write_ignition_cache(tmp_path, "000001.SZ", day_return=0.01, volume=2600)
    (tmp_path / "300750_SZ_60m.json").write_text("[]", encoding="utf-8")
    (tmp_path / "000001_SZ_60m.json").write_text("[]", encoding="utf-8")

    rows = rank_ignition_pool(tmp_path, "60m", top=5, min_return=0.025, min_volume_ratio=1.1)

    assert [row["symbol"] for row in rows] == ["300750.SZ"]
    assert rows[0]["decision"] == "进入启动候选池"
    assert "收盘强势" in rows[0]["reasons"]
    assert rows[0]["ignition_age_days"] == 2


def test_rank_60m_pool_prioritizes_intraday_relative_strength(tmp_path) -> None:
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2200)
    _write_day_cache(tmp_path, "002594.SZ", start=11.0, step=0.05, last_volume=2100)
    _write_day_cache(tmp_path, "000001.SZ", start=10.0, step=0.05, last_volume=2000)
    _write_day_cache(tmp_path, "600519.SH", start=20.0, step=0.01, last_volume=1200)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)
    _write_60m_cache(tmp_path, "002594.SZ", start=11.0, step=0.07, last_volume=2400)
    _write_60m_cache(tmp_path, "000001.SZ", start=10.0, step=0.01, last_volume=1000)
    _write_60m_cache(tmp_path, "600519.SH", start=20.0, step=-0.01, last_volume=900)

    rows = rank_60m_pool(tmp_path, top=2)

    assert rows[0]["symbol"] == "300750.SZ"
    assert rows[0]["decision"] == "进入60分钟超短研究池"
    assert "强于沪指" in rows[0]["reasons"]
    assert rows[0]["ma_alignment"] is True
    assert rows[0]["positive_bar_ratio_12"] >= 0.9
    assert rows[0]["continuation_ok"] is True
    assert rows[0]["sector_sync_ok"] is True
    assert rows[0]["sector_sync_count"] >= 2
    assert "600519.SH" not in [row["symbol"] for row in rows]


def test_score_60m_symbol_requires_daily_and_60m_cache(tmp_path) -> None:
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)

    assert score_60m_symbol(tmp_path, "300750.SZ") is None


def test_score_60m_symbol_marks_sustained_intraday_trend(tmp_path) -> None:
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2200)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)

    result = score_60m_symbol(tmp_path, "300750.SZ")

    assert result is not None
    assert result["ma_alignment"] is True
    assert result["continuation_ok"] is True
    assert result["pullback_from_12_high"] >= -0.03
    assert "60分钟持续性强" in result["reasons"]
    assert "60分钟均线顺排" in result["reasons"]


def test_rank_60m_pool_requires_sector_sync(tmp_path) -> None:
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2200)
    _write_day_cache(tmp_path, "000001.SZ", start=10.0, step=0.05, last_volume=2000)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)
    _write_60m_cache(tmp_path, "000001.SZ", start=10.0, step=0.01, last_volume=1000)

    rows = rank_60m_pool(tmp_path, top=3)

    assert rows == []


def test_ultra60_symbol_pool_uses_ranked_60m_pool(tmp_path) -> None:
    symbols = ["300750.SZ", "000001.SZ", "600519.SH"]
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2200)
    _write_day_cache(tmp_path, "002594.SZ", start=11.0, step=0.05, last_volume=2100)
    _write_day_cache(tmp_path, "000001.SZ", start=10.0, step=0.05, last_volume=2000)
    _write_day_cache(tmp_path, "600519.SH", start=20.0, step=0.01, last_volume=1200)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.08, last_volume=2600)
    _write_60m_cache(tmp_path, "002594.SZ", start=11.0, step=0.07, last_volume=2400)
    _write_60m_cache(tmp_path, "000001.SZ", start=10.0, step=0.01, last_volume=1000)
    _write_60m_cache(tmp_path, "600519.SH", start=20.0, step=-0.01, last_volume=900)

    result = _ultra60_symbol_pool(tmp_path, symbols, min_pool_size=2)

    assert result[0] == "300750.SZ"
    assert "600519.SH" not in result


def test_rank_60m_main_wave_pool_accepts_broader_setup_pool(tmp_path) -> None:
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2200)
    _write_day_cache(tmp_path, "002594.SZ", start=11.0, step=0.05, last_volume=2100)
    _write_day_cache(tmp_path, "000001.SZ", start=10.0, step=0.02, last_volume=1500)
    _write_day_cache(tmp_path, "600519.SH", start=20.0, step=0.01, last_volume=1200)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2600)
    _write_60m_cache(tmp_path, "002594.SZ", start=11.0, step=0.05, last_volume=2400)
    _write_60m_cache(tmp_path, "000001.SZ", start=10.0, step=0.01, last_volume=1000)
    _write_60m_cache(tmp_path, "600519.SH", start=20.0, step=-0.01, last_volume=900)

    rows = rank_60m_main_wave_pool(tmp_path, top=3)

    assert rows[0]["symbol"] == "300750.SZ"
    assert rows[0]["decision"] == "进入60分钟主升启动研究池"
    assert rows[0]["setup_ok"] is True
    assert rows[0]["compression_12"] <= 0.22
    assert "60分钟均线支撑" in rows[0]["reasons"]
    assert "600519.SH" not in [row["symbol"] for row in rows]


def test_60m_main_wave_pool_scores_15m_early_warning() -> None:
    datetime_module = __import__("datetime")
    start = datetime_module.datetime(2026, 2, 1, 9, 30)
    closes = [10.0] * 34 + [9.96, 9.98, 10.01, 10.05, 10.1, 10.18, 10.27, 10.38, 10.52, 10.68]
    rows = [
        {
            "trade_date": (start + datetime_module.timedelta(minutes=15 * index)).strftime("%Y-%m-%d %H:%M:%S"),
            "close": close,
            "volume": 1600 + index * 10,
        }
        for index, close in enumerate(closes)
    ]

    score = _lead_warning_score(rows, latest_time="2026-02-01 20:30:00")

    assert score >= 12


def test_multi_timeframe_early_pool_uses_small_period_stabilization(tmp_path) -> None:
    _write_day_cache(tmp_path, "688256.SH", start=10.0, step=0.04, last_volume=1800)
    _write_60m_custom_cache(tmp_path, "688256.SH", [10 + index * 0.02 for index in range(48)], 1600)
    _write_period_custom_cache(tmp_path, "688256.SH", "15m", [10 + index * 0.005 for index in range(36)] + [10.25, 10.22, 10.21, 10.24, 10.28, 10.35, 10.45, 10.58], 2400)

    result = score_multi_timeframe_symbol(tmp_path, "688256.SH")

    assert result is not None
    assert result["small_period"] == "15m"
    assert result["small_reclaim"] is True
    assert "小级别均线收复" in result["reasons"]


def test_multi_timeframe_early_pool_filters_weak_small_period(tmp_path) -> None:
    _write_day_cache(tmp_path, "688256.SH", start=10.0, step=0.04, last_volume=1800)
    _write_period_custom_cache(tmp_path, "688256.SH", "15m", [12 - index * 0.02 for index in range(48)], 1200)

    assert score_multi_timeframe_symbol(tmp_path, "688256.SH") is None


def test_rank_multi_timeframe_early_pool_orders_candidates(tmp_path) -> None:
    for symbol, boost in [("688256.SH", 0.04), ("002594.SZ", 0.01)]:
        _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=1800)
        _write_period_custom_cache(tmp_path, symbol, "15m", [10 + index * 0.005 for index in range(36)] + [10.25, 10.22, 10.21, 10.24, 10.28, 10.35, 10.45, 10.58 + boost], 2200)
        _write_60m_custom_cache(tmp_path, symbol, [10 + index * 0.01 for index in range(48)], 1600)

    rows = rank_multi_timeframe_early_pool(tmp_path, top=2)

    assert {row["symbol"] for row in rows} == {"688256.SH", "002594.SZ"}
    assert rows[0]["score"] >= rows[1]["score"]


def test_multi_timeframe_pool_can_use_5m_when_15m_is_not_ready(tmp_path) -> None:
    symbol = "688256.SH"
    _write_day_cache(tmp_path, symbol, start=10.0, step=0.04, last_volume=1800)
    _write_period_custom_cache(tmp_path, symbol, "15m", [10.40, 10.38, 10.36, 10.35, 10.34, 10.33, 10.32, 10.31, 10.30, 10.29, 10.28, 10.27, 10.26, 10.25, 10.24, 10.23, 10.22, 10.21, 10.20, 10.19, 10.18, 10.17, 10.16, 10.15, 10.14, 10.13, 10.12, 10.11, 10.10, 10.09, 10.08, 10.07, 10.06, 10.05, 10.04, 10.03], 1000)
    _write_period_custom_cache(tmp_path, symbol, "5m", [10 + index * 0.005 for index in range(36)] + [10.25, 10.22, 10.21, 10.24, 10.28, 10.35, 10.45, 10.58], 2200)
    _write_60m_custom_cache(tmp_path, symbol, [10 + index * 0.01 for index in range(48)], 1600)

    row = score_multi_timeframe_symbol(tmp_path, symbol)

    assert row is not None
    assert row["small_period"] == "5m"


def test_multi_timeframe_cache_coverage_reports_period_gaps(tmp_path) -> None:
    symbols = ["688256.SH", "002594.SZ"]
    _write_period_custom_cache(tmp_path, "688256.SH", "15m", [10.0, 10.2], 1000)
    _write_period_custom_cache(tmp_path, "688256.SH", "5m", [10.0, 10.2], 1000)
    _write_period_custom_cache(tmp_path, "002594.SZ", "15m", [10.0, 10.2], 1000)

    result = cache_coverage(tmp_path, symbols, ["5m", "15m"])

    assert result["all_periods_ready"] == 1
    five = next(row for row in result["periods"] if row["period"] == "5m")
    assert five["ready"] == 1
    assert "002594.SZ" in five["missing_symbols"]


def test_multi_timeframe_validation_uses_period_specific_strategy() -> None:
    symbols = ["688256.SH", "300223.SZ"]

    assert _candidate_for_period("30m", symbols).strategy == "short_quick_v1"
    assert _candidate_for_period("60m", symbols).strategy == "main_wave_start_60m"
    assert _candidate_for_period("day", symbols).strategy == "main_wave_trend_v3"


def test_local_cache_loader_reads_period_rows(tmp_path) -> None:
    _write_period_custom_cache(tmp_path, "688256.SH", "30m", [10.0, 10.2, 10.4], 1000)

    rows = _local_cache_loader(tmp_path, 2)("688256.SH", "30m")

    assert [row["close"] for row in rows] == [10.2, 10.4]


def test_score_60m_main_wave_symbol_requires_daily_and_60m_cache(tmp_path) -> None:
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2600)

    assert score_60m_main_wave_symbol(tmp_path, "300750.SZ") is None


def test_mainwave60_symbol_pool_uses_ranked_main_wave_pool(tmp_path) -> None:
    symbols = ["300750.SZ", "002594.SZ", "000001.SZ", "600519.SH"]
    _write_day_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2200)
    _write_day_cache(tmp_path, "002594.SZ", start=11.0, step=0.05, last_volume=2100)
    _write_day_cache(tmp_path, "000001.SZ", start=10.0, step=0.02, last_volume=1500)
    _write_day_cache(tmp_path, "600519.SH", start=20.0, step=0.01, last_volume=1200)
    _write_60m_cache(tmp_path, "300750.SZ", start=10.0, step=0.06, last_volume=2600)
    _write_60m_cache(tmp_path, "002594.SZ", start=11.0, step=0.05, last_volume=2400)
    _write_60m_cache(tmp_path, "000001.SZ", start=10.0, step=0.01, last_volume=1000)
    _write_60m_cache(tmp_path, "600519.SH", start=20.0, step=-0.01, last_volume=900)

    result = _mainwave60_symbol_pool(tmp_path, symbols, min_pool_size=2)

    assert result[0] == "300750.SZ"
    assert "002594.SZ" in result
    assert "600519.SH" not in result


def test_ignition_score_rejects_weak_volume_or_return(tmp_path) -> None:
    _write_ignition_cache(tmp_path, "300750.SZ", day_return=0.06, volume=900)
    _write_ignition_cache(tmp_path, "600519.SH", day_return=0.01, volume=2600)

    assert ignition_score(tmp_path, "300750.SZ", min_return=0.025, min_volume_ratio=1.1) is None
    assert ignition_score(tmp_path, "600519.SH", min_return=0.025, min_volume_ratio=1.1) is None


def test_strength_reasons_explain_score_components() -> None:
    result = _strength_reasons({"momentum_20d": 0.35, "momentum_5d": 0.1, "volume_ratio": 2.0})

    assert result == ["20日动量强", "5日加速", "明显放量"]


def test_symbol_group_marks_elite_sector_leaders() -> None:
    result = _symbol_group("688256.SH")

    assert result["code"] == "AI"
    assert result["is_leader"] is True


def test_best_passing_pool_prefers_widest_valid_pool() -> None:
    result = best_passing_pool([
        {"width": 6, "target_met": True, "average_return": 0.07, "closed_trades": 4},
        {"width": 12, "target_met": False, "average_return": 0.04, "closed_trades": 5},
        {"width": 10, "target_met": True, "average_return": 0.052, "closed_trades": 5},
    ])

    assert result is not None
    assert result["width"] == 10


def _write_day_cache(tmp_path, symbol: str, *, start: float, step: float, last_volume: float) -> None:
    rows = []
    for index in range(80):
        close = start + index * step
        rows.append({
            "symbol": symbol,
            "trade_date": f"2026-01-{index + 1:02d}",
            "open": close * 0.99,
            "high": close * 1.01,
            "low": close * 0.98,
            "close": close,
            "volume": last_volume if index == 79 else 1000,
        })
    (tmp_path / f"{symbol.replace('.', '_')}_day.json").write_text(json_dumps(rows), encoding="utf-8")


def _write_ignition_cache(tmp_path, symbol: str, *, day_return: float, volume: float, ignition_offset: int = 0) -> None:
    rows = []
    ignition_index = 7 - ignition_offset
    for index in range(8):
        open_price = 10.0 + index * 0.05
        close = open_price * (1 + day_return) if index == ignition_index else open_price * 1.005
        rows.append({
            "symbol": symbol,
            "trade_date": f"2026-02-{index + 1:02d}",
            "open": open_price,
            "high": close * 1.01,
            "low": open_price * 0.99,
            "close": close,
            "volume": volume if index == ignition_index else 1000,
        })
    (tmp_path / f"{symbol.replace('.', '_')}_day.json").write_text(json_dumps(rows), encoding="utf-8")


def _write_60m_cache(tmp_path, symbol: str, *, start: float, step: float, last_volume: float) -> None:
    rows = []
    for index in range(48):
        close = start + index * step
        rows.append({
            "symbol": symbol,
            "trade_date": f"2026-02-{index + 1:02d} 10:30:00",
            "open": close * 0.99,
            "high": close * 1.015,
            "low": close * 0.985,
            "close": close,
            "volume": last_volume if index == 47 else 1000,
        })
    (tmp_path / f"{symbol.replace('.', '_')}_60m.json").write_text(json_dumps(rows), encoding="utf-8")


def _write_60m_custom_cache(tmp_path, symbol: str, closes: list[float], last_volume: float) -> None:
    rows = []
    for index, close in enumerate(closes):
        rows.append({
            "symbol": symbol,
            "trade_date": f"2026-03-{index + 1:02d} 10:30:00",
            "open": close * 0.99,
            "high": close * 1.015,
            "low": close * 0.985,
            "close": close,
            "volume": last_volume if index == len(closes) - 1 else 1000,
        })
    (tmp_path / f"{symbol.replace('.', '_')}_60m.json").write_text(json_dumps(rows), encoding="utf-8")


def _write_period_custom_cache(tmp_path, symbol: str, period: str, closes: list[float], last_volume: float) -> None:
    rows = []
    for index, close in enumerate(closes):
        rows.append({
            "symbol": symbol,
            "trade_date": f"2026-04-{index + 1:02d} 10:30:00",
            "open": close * 0.99,
            "high": close * 1.015,
            "low": close * 0.985,
            "close": close,
            "volume": last_volume if index == len(closes) - 1 else 1000,
        })
    (tmp_path / f"{symbol.replace('.', '_')}_{period}.json").write_text(json_dumps(rows), encoding="utf-8")


def json_dumps(rows: list[dict[str, object]]) -> str:
    import json

    return json.dumps(rows)


def test_symbol_from_cache_name_formats_a_share_symbol() -> None:
    assert _symbol_from_cache_name("300750_SZ_30m.json", "_30m.json") == "300750.SZ"
    assert _symbol_from_cache_name("600519_SH_day.json", "_day.json") == "600519.SH"


def test_random_symbol_sampling_requires_all_candidate_periods(tmp_path) -> None:
    for name in [
        "300750_SZ_30m.json",
        "300750_SZ_60m.json",
        "600519_SH_30m.json",
        "000001_SH_30m.json",
        "399001_SZ_30m.json",
    ]:
        (tmp_path / name).write_text("[]", encoding="utf-8")

    assert _symbols_with_periods(tmp_path, ["30m", "60m"]) == ["300750.SZ"]
    assert _symbols_with_periods(tmp_path, ["30m"]) == ["300750.SZ", "600519.SH"]


def test_with_random_symbols_overrides_fixed_candidate_symbols(tmp_path) -> None:
    for name in ["300750_SZ_day.json", "600519_SH_day.json"]:
        (tmp_path / name).write_text("[]", encoding="utf-8")
    candidate = StrategyCandidate(
        id="case",
        description="fixed",
        strategy="main_wave_trend_v3",
        playbook="main_wave_swing",
        periods=["day"],
        symbols=["000001.SZ"],
        params={},
    )

    sampled = _with_random_symbols(candidate, tmp_path, 1, random.Random(1))

    assert sampled.symbols != ["000001.SZ"]
    assert len(sampled.symbols) == 1
    assert sampled.playbook == "main_wave_swing"


def test_research_provider_scores_sector_and_cached_events(tmp_path) -> None:
    events_path = tmp_path / "events.json"
    events_path.write_text(
        """[
  {"symbol":"300750.SZ","type":"news","source":"test","title":"good","summary":"","published_at":"2026-05-01","sentiment":0.8,"impact":1.0},
  {"symbol":"300750.SZ","type":"notice","source":"test","title":"notice","summary":"","published_at":"2026-05-01","sentiment":0.4,"impact":1.0}
]""",
        encoding="utf-8",
    )
    candidate = StrategyCandidate(
        id="case",
        description="fixed",
        strategy="main_wave_trend_v3",
        playbook="main_wave_swing",
        periods=["day"],
        symbols=["300750.SZ"],
        params={},
    )
    provider = _make_research_provider(events_path)

    score = provider(candidate, "300750.SZ", "day", {
        "closed_trades": 10,
        "average_return": 0.02,
        "profit_factor": 1.6,
        "win_rate": 0.6,
        "max_drawdown": 0.05,
        "average_holding_days": 8.0,
    })

    assert score["research_score"] > 60
    assert score["components"]["news"] > 50


def test_best_by_period_ranks_each_period_independently() -> None:
    leaderboard = [
        {
            "candidate_id": "mixed",
            "description": "mixed",
            "strategy": "short_quick_v1",
            "playbook": "intraday_quick",
            "cases": [
                {"period": "15m", "score": -5, "technical_score": -5, "research_score": 50, "closed_trades": 8, "win_rate": 0.5, "average_return": 0.01, "profit_factor": 1.2, "max_drawdown": 0.03, "average_holding_days": 1, "qualified": True},
                {"period": "30m", "score": -20, "technical_score": -20, "research_score": 50, "closed_trades": 1, "win_rate": 0, "average_return": -0.02, "profit_factor": 0, "max_drawdown": 0.08, "average_holding_days": 1, "qualified": False},
            ],
        },
        {
            "candidate_id": "thirty",
            "description": "thirty",
            "strategy": "short_quick_v1",
            "playbook": "intraday_quick",
            "cases": [
                {"period": "30m", "score": -4, "technical_score": -4, "research_score": 50, "closed_trades": 9, "win_rate": 0.6, "average_return": 0.02, "profit_factor": 1.4, "max_drawdown": 0.04, "average_holding_days": 1, "qualified": True},
            ],
        },
    ]

    result = _best_by_period(leaderboard)

    assert result["15m"]["best"]["candidate_id"] == "mixed"
    assert result["30m"]["best"]["candidate_id"] == "thirty"
    assert result["15m"]["qualified"] is True
    assert result["day"]["best"] is None


def test_return_leader_by_period_prioritizes_average_return() -> None:
    leaderboard = [
        {
            "candidate_id": "score_best",
            "description": "score",
            "strategy": "short_quick_v1",
            "playbook": "intraday_quick",
            "cases": [
                {"period": "60m", "score": 5, "technical_score": 5, "research_score": 50, "closed_trades": 8, "win_rate": 0.6, "average_return": 0.002, "profit_factor": 1.4, "max_drawdown": 0.03, "average_holding_days": 1, "qualified": True},
            ],
        },
        {
            "candidate_id": "return_best",
            "description": "return",
            "strategy": "short_quick_v1",
            "playbook": "intraday_quick",
            "cases": [
                {"period": "60m", "score": 1, "technical_score": 1, "research_score": 50, "closed_trades": 6, "win_rate": 0.4, "average_return": 0.006, "profit_factor": 1.2, "max_drawdown": 0.05, "average_holding_days": 1, "qualified": True},
            ],
        },
        {
            "candidate_id": "overfit_return",
            "description": "overfit",
            "strategy": "short_quick_v1",
            "playbook": "intraday_quick",
            "cases": [
                {"period": "60m", "score": 1, "technical_score": 1, "research_score": 50, "closed_trades": 1, "win_rate": 1.0, "average_return": 0.02, "profit_factor": 9.0, "max_drawdown": 0.01, "average_holding_days": 1, "qualified": False},
            ],
        },
    ]

    result = _return_leader_by_period(leaderboard)

    assert result["60m"]["best"]["candidate_id"] == "return_best"


def test_research_universe_includes_monitor_and_theme_symbols() -> None:
    from strategy_optimizer.research_universe import research_symbols

    symbols = research_symbols(["ai", "robotics"])

    assert "688256.SH" in symbols
    assert "300124.SZ" in symbols
    assert "002594.SZ" in symbols
    assert len(symbols) == len(set(symbols))


def test_60m_compatible_pool_groups_expand_fit_without_no_signal() -> None:
    rows = [
        {"symbol": "A", "fit": "fit", "average_return": 0.04, "win_rate": 0.7, "closed_trades": 3, "max_drawdown": 0.01},
        {"symbol": "B", "fit": "watch", "average_return": 0.024, "win_rate": 0.5, "closed_trades": 2, "max_drawdown": 0.02},
        {"symbol": "C", "fit": "watch", "average_return": 0.01, "win_rate": 1.0, "closed_trades": 1, "max_drawdown": 0.0},
        {"symbol": "D", "fit": "no_signal", "average_return": 0.2, "win_rate": 1.0, "closed_trades": 0, "max_drawdown": 0.0},
    ]

    groups = compatible_pool_groups(rows)

    assert groups["fit_only"] == ["A"]
    assert groups["fit_plus_watch"] == ["A", "B", "C"]
    assert groups["compatible_quality"] == ["A", "B"]
    assert groups["compatible_broad"] == ["A", "B", "C"]
    assert "D" not in groups["compatible_broad"]


def test_60m_fit_classifier_defaults_to_runner_artifact() -> None:
    assert RUNNER_FIT_CLASSIFICATION_SOURCE.name == "60m_fit_runner_exit_tuning.json"
    assert RUNNER_FIT_CLASSIFICATION_OUTPUT.name == "60m_runner_symbol_fit_classification.json"


def test_60m_runner_robust_filter_requires_oos_trade_quality() -> None:
    passing = {
        "full": {"average_return": 0.08, "closed_trades": 3, "average_holding_days": 4},
        "last_30pct_oos": {"average_return": 0.03, "closed_trades": 1, "win_rate": 0.6, "average_holding_days": 4},
    }
    weak_oos = {
        "full": {"average_return": 0.08, "closed_trades": 3, "average_holding_days": 4},
        "last_30pct_oos": {"average_return": 0.01, "closed_trades": 1, "win_rate": 0.6, "average_holding_days": 4},
    }

    assert robust_symbol_passes(passing) is True
    assert robust_symbol_passes(weak_oos) is False


def test_60m_runner_robust_candidates_use_fit_and_watch_only() -> None:
    artifact = {
        "rows": [
            {"symbol": "A", "fit": "fit"},
            {"symbol": "B", "fit": "watch"},
            {"symbol": "C", "fit": "reject"},
            {"symbol": "D", "fit": "no_signal"},
        ]
    }

    assert runner_robust_candidate_symbols(artifact) == ["A", "B"]


def test_60m_runner_promotion_requires_multiple_robust_symbols() -> None:
    assert runner_robust_promotion_ready(["002008.SZ"]) is False
    assert runner_robust_promotion_ready(["A", "B", "C"]) is True


def test_60m_runner_similarity_scores_closer_features_higher() -> None:
    prototype = {"volume_ratio": 1.2, "ma7_ma13": 0.02, "macd_hist_pct": 0.001}
    close = {"volume_ratio": 1.21, "ma7_ma13": 0.021, "macd_hist_pct": 0.0011}
    far = {"volume_ratio": 2.0, "ma7_ma13": -0.02, "macd_hist_pct": -0.004}

    assert runner_similarity_score(prototype, close) > runner_similarity_score(prototype, far)
    assert runner_average_features([prototype, close])["volume_ratio"] == 1.205


def test_60m_runner_feedback_score_rewards_oos_return() -> None:
    full = {"average_return": 0.08, "win_rate": 0.7, "closed_trades": 4, "max_drawdown": 0.01, "average_holding_days": 4}
    good_oos = {"average_return": 0.04, "win_rate": 0.7, "closed_trades": 2, "max_drawdown": 0.01, "average_holding_days": 4}
    weak_oos = {"average_return": -0.01, "win_rate": 0.4, "closed_trades": 1, "max_drawdown": 0.03, "average_holding_days": 4}

    assert runner_feedback_score(full, good_oos) > runner_feedback_score(full, weak_oos)
    assert runner_combined_score(40, 80) > runner_combined_score(80, 20)


def test_60m_feedback_top_oos_helpers_require_full_and_last30_pass() -> None:
    similarity = {"rows": [{"symbol": "A"}, {"symbol": "B"}, {"symbol": "C"}]}
    passing = [
        {"scenario": "feedback_top_full_reference", "target_met": True},
        {"scenario": "feedback_top_last_30pct_oos", "target_met": True},
    ]
    failing = [
        {"scenario": "feedback_top_full_reference", "target_met": True},
        {"scenario": "feedback_top_last_30pct_oos", "target_met": False},
    ]

    assert top_symbols_from_similarity(similarity, 2) == ["A", "B"]
    assert feedback_top_oos_pass(passing) is True
    assert feedback_top_oos_pass(failing) is False


def test_60m_walk_forward_compacts_metrics_without_params() -> None:
    metrics = {
        "average_return": 0.05,
        "win_rate": 0.6,
        "closed_trades": 2,
        "max_drawdown": 0.01,
        "average_holding_days": 3,
        "target_met": False,
        "params": {"ignored": True},
    }

    compact = walk_forward_compact_metrics(metrics)

    assert compact["average_return"] == 0.05
    assert "params" not in compact


def test_60m_walk_forward_parses_rolling_windows() -> None:
    windows = parse_rolling_windows(["0.0:0.5:0.5:0.7"])

    assert windows == [{"name": "0.0:0.5:0.5:0.7", "train_fraction": [0.0, 0.5], "test_fraction": [0.5, 0.7]}]


def test_60m_walk_forward_summarizes_rolling_validations() -> None:
    summary = summarize_rolling_validations([
        {"best_validation": {"target_met": True, "average_return": 0.08, "closed_trades": 2}},
        {"best_validation": {"target_met": False, "average_return": 0.02, "closed_trades": 1}},
    ])

    assert summary["pass_count"] == 1
    assert summary["average_return"] == 0.05
    assert summary["promotion_ready"] is False


def test_60m_micro_trigger_scores_lower_period_reclaim() -> None:
    closes = [10.0] * 34 + [9.96, 9.98, 10.01, 10.05, 10.1, 10.18, 10.27, 10.38, 10.52, 10.68]
    volumes = [1000.0] * 34 + [1500.0 + index * 20 for index in range(10)]
    ma7 = micro_trigger_sma_series(closes, 7)
    ma13 = micro_trigger_sma_series(closes, 13)
    ma34 = micro_trigger_sma_series(closes, 34)
    volume_ma = micro_trigger_sma_series(volumes, 20)
    hist = micro_trigger_macd_hist(closes)

    assert micro_trigger_lead_event_score(len(closes) - 1, closes, volumes, ma7, ma13, ma34, volume_ma, hist) >= 12


def test_60m_micro_trigger_summarizes_trade_quality() -> None:
    summary = micro_trigger_summarize_trades(
        [
            {"return": 0.06, "holding_days": 2.0},
            {"return": -0.02, "holding_days": 1.0},
        ],
        symbol_count=1,
    )

    assert summary["closed_trades"] == 2.0
    assert summary["average_return"] == 0.02
    assert summary["win_rate"] == 0.5


def test_60m_micro_trigger_compacts_best_summary() -> None:
    compact = micro_trigger_compact_summary({
        "lead_period": "15m",
        "average_return": 0.05,
        "win_rate": 0.6,
        "closed_trades": 2.0,
        "average_holding_days": 3.0,
        "target_met": False,
        "sample_trades": [{"ignored": True}],
    })

    assert compact == {
        "lead_period": "15m",
        "average_return": 0.05,
        "win_rate": 0.6,
        "closed_trades": 2.0,
        "average_holding_days": 3.0,
        "target_met": False,
    }


def test_60m_micro_confirmation_grid_contains_strict_variants() -> None:
    rows = micro_confirmation_grid()

    assert any(row["min_60m_momentum_pct"] >= 0.01 and row["min_60m_macd_hist_pct"] >= 0 for row in rows)
    assert any(row["min_lead_score"] == MICRO_TRIGGER_DEFAULT_CONFIRMATION["min_lead_score"] for row in rows)


def test_60m_micro_confirmation_can_reject_weak_60m_bar() -> None:
    datetime_module = __import__("datetime")
    start = datetime_module.datetime(2026, 2, 1, 9, 30)
    rows = [
        {
            "trade_date": (start + datetime_module.timedelta(hours=index)).strftime("%Y-%m-%d %H:%M:%S"),
            "close": 10.0 + index * 0.001,
        }
        for index in range(50)
    ]
    trigger_time = start + datetime_module.timedelta(hours=45)

    assert micro_trigger_next_confirmed_60m_index(rows, trigger_time, start=0, confirmation={**MICRO_TRIGGER_DEFAULT_CONFIRMATION, "min_60m_momentum_pct": 0.05}) is None
