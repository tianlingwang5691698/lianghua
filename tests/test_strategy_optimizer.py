from __future__ import annotations

import random

from strategy_optimizer.search_strategy_candidates import _symbol_from_cache_name
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.search_strategy_candidates import _with_random_symbols
from strategy_optimizer.strategy_validator import StrategyCandidate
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
