from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable

from app.api.data import MARKET_MONITOR_GROUPS
from packages.backtest.signal_performance import evaluate_signal_performance
from packages.strategies.ma_reversion_w_macd import ma_reversion_w_macd_signals
from packages.strategies.main_wave_trend_v2 import main_wave_trend_v2_signals
from packages.strategies.main_wave_trend_v3 import main_wave_trend_v3_signals
from packages.strategies.main_wave_start_60m import main_wave_start_60m_signals
from packages.strategies.multi_timeframe_early_5m import multi_timeframe_early_5m_signals
from packages.strategies.short_quick_v1 import short_quick_v1_signals
from packages.strategies.swing_pullback_60m import swing_pullback_60m_signals
from packages.strategies.volume_retest_60m import volume_retest_60m_signals


@dataclass(frozen=True)
class StrategyCandidate:
    id: str
    description: str
    strategy: str
    playbook: str
    periods: list[str]
    symbols: list[str]
    params: dict[str, Any]


def validate_candidate(
    candidate: StrategyCandidate,
    load_bars: Callable[[str, str], list[dict[str, Any]]],
    research_provider: Callable[[StrategyCandidate, str, str, dict[str, object]], dict[str, object]] | None = None,
) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    context_cache: dict[str, list[dict[str, Any]]] = {}
    for period in candidate.periods:
        context_cache[period] = load_bars("000001.SH", period)
        for symbol in candidate.symbols:
            self_context_bars = _self_context_bars(candidate.params.get("entry_filters", {}), symbol, load_bars)
            sector_context_bars = _sector_context_bars(candidate.params.get("entry_filters", {}), symbol, load_bars)
            lead_context_bars = _lead_context_bars(candidate.params.get("entry_filters", {}), symbol, load_bars)
            metrics = evaluate_candidate_case(
                candidate,
                symbol,
                period,
                load_bars(symbol, period),
                research_provider,
                context_bars=context_cache[period],
                self_context_bars=self_context_bars,
                sector_context_bars=sector_context_bars,
                lead_context_bars=lead_context_bars,
            )
            rows.append(metrics)
    average_score = round(sum(float(row["score"]) for row in rows) / max(len(rows), 1), 4)
    return {
        "candidate_id": candidate.id,
        "description": candidate.description,
        "strategy": candidate.strategy,
        "playbook": candidate.playbook,
        "average_score": average_score,
        "qualified_cases": sum(1 for row in rows if bool(row["qualified"])),
        "case_count": len(rows),
        "cases": rows,
    }


def evaluate_candidate_case(
    candidate: StrategyCandidate,
    symbol: str,
    period: str,
    bars: list[dict[str, Any]],
    research_provider: Callable[[StrategyCandidate, str, str, dict[str, object]], dict[str, object]] | None = None,
    context_bars: list[dict[str, Any]] | None = None,
    self_context_bars: list[dict[str, Any]] | None = None,
    sector_context_bars: list[list[dict[str, Any]]] | None = None,
    lead_context_bars: list[dict[str, Any]] | None = None,
) -> dict[str, object]:
    signals = _run_strategy(candidate.strategy, bars, {**_period_params(period), **_strategy_params(candidate.params)})
    formatted_signals = [_format_signal(signal, candidate.strategy) for signal in signals]
    filter_result = _apply_entry_filters(
        formatted_signals,
        bars,
        candidate.params.get("entry_filters", {}),
        context_bars,
        self_context_bars,
        sector_context_bars,
        lead_context_bars,
    )
    metrics = evaluate_signal_performance(filter_result["signals"])
    technical_score = strategy_score(metrics, period=period, playbook=candidate.playbook)
    research = research_provider(candidate, symbol, period, metrics) if research_provider else _neutral_research_score()
    research_score = float(research.get("research_score", 50))
    research_bonus = round((research_score - 50.0) * 0.08, 4)
    score = round(technical_score + research_bonus, 4)
    return {
        "symbol": symbol,
        "period": period,
        "strategy": candidate.strategy,
        "playbook": candidate.playbook,
        "score": score,
        "technical_score": technical_score,
        "research_score": round(research_score, 1),
        "research_bonus": research_bonus,
        "research_rating": str(research.get("rating", "中性")),
        "research_components": research.get("components", {}),
        "signal_count": len(signals),
        "filtered_signal_count": len(filter_result["signals"]),
        "entry_filter": filter_result["summary"],
        "closed_trades": metrics["closed_trades"],
        "win_rate": metrics["win_rate"],
        "average_return": metrics["average_return"],
        "profit_factor": metrics["profit_factor"],
        "max_drawdown": metrics["max_drawdown"],
        "average_holding_days": metrics["average_holding_days"],
        "qualified": is_qualified(metrics, period, candidate.playbook),
    }


def strategy_score(metrics: dict[str, object], *, period: str, playbook: str = "") -> float:
    closed = int(metrics.get("closed_trades") or 0)
    average_return = float(metrics.get("average_return") or 0)
    profit_factor = float(metrics.get("profit_factor") or 0)
    win_rate = float(metrics.get("win_rate") or 0)
    max_drawdown = float(metrics.get("max_drawdown") or 0)
    holding_days = float(metrics.get("average_holding_days") or 0)
    rule = _playbook_rule(period, playbook)
    min_trades = int(rule["min_trades"])
    sample_penalty = max(min_trades - closed, 0) * float(rule["sample_penalty"])
    holding_penalty = max(holding_days - float(rule["target_holding_days"]), 0.0) * float(rule["holding_penalty"])
    negative_return_penalty = 8.0 if average_return <= 0 else 0.0
    dead_penalty = 25.0 if closed == 0 else 0.0
    return round(
        average_return * float(rule["return_weight"])
        + profit_factor * float(rule["profit_factor_weight"])
        + win_rate * float(rule["win_rate_weight"])
        - max_drawdown * float(rule["drawdown_weight"])
        - holding_penalty
        - sample_penalty
        - negative_return_penalty
        - dead_penalty,
        4,
    )


def is_qualified(metrics: dict[str, object], period: str, playbook: str = "") -> bool:
    rule = _playbook_rule(period, playbook)
    return (
        int(metrics.get("closed_trades") or 0) >= int(rule["min_trades"])
        and float(metrics.get("average_return") or 0) > 0
        and float(metrics.get("max_drawdown") or 0) <= float(rule["max_drawdown"])
        and float(metrics.get("average_holding_days") or 0) <= float(rule["target_holding_days"])
    )


def _run_strategy(strategy: str, bars: list[dict[str, Any]], params: dict[str, Any]) -> list[object]:
    if strategy == "main_wave_trend_v2":
        return list(main_wave_trend_v2_signals(bars, **params))
    if strategy == "main_wave_trend_v3":
        return list(main_wave_trend_v3_signals(bars, **params))
    if strategy == "main_wave_start_60m":
        allowed_keys = {
            "quantity",
            "breakout_lookback",
            "compression_lookback",
            "max_compression_pct",
            "min_breakout_pct",
            "volume_window",
            "min_volume_ratio",
            "ma_alignment_tolerance_pct",
            "min_ma13_slope",
            "min_ma34_slope",
            "min_macd_hist_pct",
            "min_close_position",
            "confirmation_lookback",
            "retest_tolerance_pct",
            "max_failed_retest_pct",
            "confirmation_breakout_pct",
            "min_retest_rebound_pct",
            "semi_confirmation_enabled",
            "min_hold_above_breakout_bars",
            "target_pct",
            "stop_loss_pct",
            "trailing_activation_pct",
            "trailing_giveback_pct",
            "breakeven_activation_pct",
            "breakeven_floor_pct",
            "early_failure_bars",
            "early_failure_return_pct",
            "early_failure_peak_pct",
            "profit_lock_activation_pct",
            "profit_lock_floor_pct",
            "max_hold_bars",
        }
        allowed = {key: value for key, value in params.items() if key in allowed_keys}
        return list(main_wave_start_60m_signals(bars, **allowed))
    if strategy == "ma_reversion_w_macd":
        allowed = {key: value for key, value in params.items() if key in {"quantity"}}
        return list(ma_reversion_w_macd_signals(bars, **allowed))
    if strategy == "multi_timeframe_early_5m":
        allowed_keys = {
            "quantity",
            "compression_window",
            "max_compression_pct",
            "min_momentum_6_pct",
            "min_volume_ratio",
            "breakout_lookback",
            "min_breakout_pct",
            "require_platform_breakout",
            "require_breakout_retest",
            "retest_lookback",
            "retest_tolerance_pct",
            "min_retest_rebound_pct",
            "min_close_position",
            "target_pct",
            "stop_loss_pct",
            "trailing_activation_pct",
            "trailing_giveback_pct",
            "early_failure_bars",
            "early_failure_return_pct",
            "max_hold_bars",
        }
        allowed = {key: value for key, value in params.items() if key in allowed_keys}
        return list(multi_timeframe_early_5m_signals(bars, **allowed))
    if strategy == "short_quick_v1":
        allowed_keys = {
            "quantity",
            "volume_window",
            "breakout_lookback",
            "min_volume_ratio",
            "min_reclaim_pct",
            "max_chase_pct",
            "pullback_lookback",
            "pullback_ma_pct",
            "momentum_lookback",
            "min_momentum_pct",
            "max_momentum_pct",
            "min_macd_hist_pct",
            "allow_soft_trend",
            "retest_lookback",
            "retest_tolerance_pct",
            "secondary_start_enabled",
            "secondary_start_lookback",
            "secondary_pullback_pct",
            "secondary_min_rebound_pct",
            "ignition_lookback_sessions",
            "min_ignition_return_pct",
            "min_ignition_volume_ratio",
            "max_bars_after_ignition",
            "consolidation_bars",
            "max_consolidation_range_pct",
            "min_close_position",
            "max_upper_shadow_pct",
            "slope_bars",
            "min_ma13_slope",
            "min_ma34_slope",
            "target_pct",
            "intrabar_target_enabled",
            "stop_loss_pct",
            "trailing_activation_pct",
            "trailing_giveback_pct",
            "breakeven_activation_pct",
            "breakeven_floor_pct",
            "momentum_exit_min_return_pct",
            "exit_mode",
            "max_hold_bars",
            "runner_min_bars",
            "runner_max_hold_bars",
        }
        allowed = {key: value for key, value in params.items() if key in allowed_keys}
        return list(short_quick_v1_signals(bars, **allowed))
    if strategy == "swing_pullback_60m":
        allowed_keys = {
            "quantity",
            "volume_window",
            "daily_trend_mode",
            "min_daily_momentum_pct",
            "min_volume_ratio",
            "min_ma77_ratio",
            "min_ma77_slope",
            "pullback_lookback",
            "pullback_ma_pct",
            "max_chase_pct",
            "min_macd_recover_bars",
            "macd_floor_pct",
            "min_close_position",
            "reversal_confirm_enabled",
            "reversal_volume_ratio",
            "reversal_close_above_prior_high_pct",
            "reclaim_entry_enabled",
            "reclaim_lookback",
            "reclaim_ma_pct",
            "reclaim_min_momentum_pct",
            "reclaim_volume_ratio",
            "target_pct",
            "stop_loss_pct",
            "trailing_activation_pct",
            "trailing_giveback_pct",
            "time_stop_bars",
            "min_profit_after_time_pct",
            "macd_exit_floor_pct",
            "max_hold_bars",
        }
        allowed = {key: value for key, value in params.items() if key in allowed_keys}
        return list(swing_pullback_60m_signals(bars, **allowed))
    if strategy == "volume_retest_60m":
        allowed_keys = {
            "quantity",
            "breakout_lookback",
            "retest_lookback",
            "volume_window",
            "min_breakout_pct",
            "min_breakout_volume_ratio",
            "retest_tolerance_pct",
            "max_failed_retest_pct",
            "restart_breakout_pct",
            "min_restart_volume_ratio",
            "min_restart_body_pct",
            "min_retest_rebound_pct",
            "min_retest_close_hold_pct",
            "ma_alignment_tolerance_pct",
            "min_ma13_slope",
            "min_close_position",
            "min_macd_hist_pct",
            "target_pct",
            "stop_loss_pct",
            "trailing_activation_pct",
            "trailing_giveback_pct",
            "time_stop_bars",
            "max_hold_bars",
        }
        allowed = {key: value for key, value in params.items() if key in allowed_keys}
        return list(volume_retest_60m_signals(bars, **allowed))
    raise ValueError(f"unsupported strategy: {strategy}")


def _strategy_params(params: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in params.items() if key != "entry_filters"}


def _self_context_bars(
    raw_filters: object,
    symbol: str,
    load_bars: Callable[[str, str], list[dict[str, Any]]],
) -> list[dict[str, Any]] | None:
    filters = raw_filters if isinstance(raw_filters, dict) else {}
    period = str(filters.get("self_context_period") or "")
    return load_bars(symbol, period) if period else None


def _sector_context_bars(
    raw_filters: object,
    symbol: str,
    load_bars: Callable[[str, str], list[dict[str, Any]]],
) -> list[list[dict[str, Any]]] | None:
    filters = raw_filters if isinstance(raw_filters, dict) else {}
    period = str(filters.get("sector_sync_period") or "")
    if not period:
        return None
    peers = _sector_peers(symbol)
    return [load_bars(peer, period) for peer in peers if peer != symbol]


def _lead_context_bars(
    raw_filters: object,
    symbol: str,
    load_bars: Callable[[str, str], list[dict[str, Any]]],
) -> list[dict[str, Any]] | None:
    filters = raw_filters if isinstance(raw_filters, dict) else {}
    period = str(filters.get("lead_context_period") or "")
    return load_bars(symbol, period) if period else None


def _apply_entry_filters(
    signals: list[dict[str, object]],
    bars: list[dict[str, Any]],
    raw_filters: object,
    context_bars: list[dict[str, Any]] | None = None,
    self_context_bars: list[dict[str, Any]] | None = None,
    sector_context_bars: list[list[dict[str, Any]]] | None = None,
    lead_context_bars: list[dict[str, Any]] | None = None,
) -> dict[str, object]:
    filters = raw_filters if isinstance(raw_filters, dict) else {}
    if not filters:
        return {"signals": signals, "summary": {"enabled": False, "rejected_buys": 0}}
    bars_by_time = {str(row.get("trade_date") or row.get("time") or ""): (index, row) for index, row in enumerate(bars)}
    output: list[dict[str, object]] = []
    accepted_position = False
    rejected_buys = 0
    for signal in signals:
        side = str(signal.get("side", "")).lower()
        if side == "buy":
            match = bars_by_time.get(str(signal.get("time", "")))
            if match is not None and _entry_filter_passes(
                match[0],
                match[1],
                bars,
                filters,
                context_bars,
                self_context_bars,
                sector_context_bars,
                lead_context_bars,
            ):
                output.append(signal)
                accepted_position = True
            else:
                rejected_buys += 1
                accepted_position = False
            continue
        if side == "sell":
            if accepted_position:
                output.append(signal)
                accepted_position = False
            continue
        output.append(signal)
    return {
        "signals": output,
        "summary": {
            "enabled": True,
            "rejected_buys": rejected_buys,
            "min_trend_strength": filters.get("min_trend_strength"),
            "min_volume_ratio": filters.get("min_volume_ratio"),
            "max_chase_pct": filters.get("max_chase_pct"),
            "min_quality_score": filters.get("min_quality_score"),
            "relative_strength_lookback": filters.get("relative_strength_lookback"),
            "min_relative_strength_pct": filters.get("min_relative_strength_pct"),
            "min_context_momentum_pct": filters.get("min_context_momentum_pct"),
            "min_context_ma_bias_pct": filters.get("min_context_ma_bias_pct"),
            "context_ma_window": filters.get("context_ma_window"),
            "self_context_period": filters.get("self_context_period"),
            "self_context_ma_window": filters.get("self_context_ma_window"),
            "min_self_context_ma_bias_pct": filters.get("min_self_context_ma_bias_pct"),
            "min_self_context_momentum_pct": filters.get("min_self_context_momentum_pct"),
            "sector_sync_period": filters.get("sector_sync_period"),
            "min_sector_sync_count": filters.get("min_sector_sync_count"),
            "min_sector_member_momentum_pct": filters.get("min_sector_member_momentum_pct"),
            "min_sector_momentum_pct": filters.get("min_sector_momentum_pct"),
            "lead_context_period": filters.get("lead_context_period"),
            "lead_context_lookback_hours": filters.get("lead_context_lookback_hours"),
            "min_lead_context_score": filters.get("min_lead_context_score"),
        },
    }


def _entry_filter_passes(
    index: int,
    bar: dict[str, Any],
    bars: list[dict[str, Any]],
    filters: dict[str, object],
    context_bars: list[dict[str, Any]] | None = None,
    self_context_bars: list[dict[str, Any]] | None = None,
    sector_context_bars: list[list[dict[str, Any]]] | None = None,
    lead_context_bars: list[dict[str, Any]] | None = None,
) -> bool:
    closes = [_float(row.get("close")) for row in bars[: index + 1]]
    volumes = [_float(row.get("volume")) for row in bars[: index + 1]]
    ma13 = _sma_value(closes, 13)
    ma77 = _sma_value(closes, 77)
    volume_ma20 = _sma_value(volumes, 20)
    close = _float(bar.get("close"))
    volume = _float(bar.get("volume"))
    if close <= 0:
        return False
    min_trend_strength = float(filters.get("min_trend_strength") or 0)
    if min_trend_strength and (ma77 <= 0 or close / ma77 - 1 < min_trend_strength):
        return False
    min_volume_ratio = float(filters.get("min_volume_ratio") or 0)
    if min_volume_ratio and (volume_ma20 <= 0 or volume / volume_ma20 < min_volume_ratio):
        return False
    max_chase_pct = float(filters.get("max_chase_pct") or 0)
    if max_chase_pct and ma13 > 0 and close / ma13 - 1 > max_chase_pct:
        return False
    min_quality_score = float(filters.get("min_quality_score") or 0)
    if min_quality_score and index >= 20:
        recent_low = min(closes[-20:])
        recent_high = max(closes[-20:])
        quality = ((close - recent_low) / recent_low * 100 if recent_low else 0) + (volume / volume_ma20 * 10 if volume_ma20 else 0)
        if quality < min_quality_score:
            return False
    if not _relative_strength_passes(index, bar, bars, filters, context_bars):
        return False
    if not _context_regime_passes(index, bar, filters, context_bars):
        return False
    if not _self_context_regime_passes(bar, filters, self_context_bars):
        return False
    if not _sector_sync_passes(bar, filters, sector_context_bars):
        return False
    if not _lead_context_passes(bar, filters, lead_context_bars):
        return False
    return True


def _relative_strength_passes(
    index: int,
    bar: dict[str, Any],
    bars: list[dict[str, Any]],
    filters: dict[str, object],
    context_bars: list[dict[str, Any]] | None,
) -> bool:
    lookback = int(filters.get("relative_strength_lookback") or 0)
    if lookback <= 0:
        return True
    if context_bars is None or index < lookback:
        return False
    context_by_time = {str(row.get("trade_date") or row.get("time") or ""): pos for pos, row in enumerate(context_bars)}
    context_index = context_by_time.get(str(bar.get("trade_date") or bar.get("time") or ""))
    if context_index is None or context_index < lookback:
        return False
    symbol_previous = _float(bars[index - lookback].get("close"))
    context_close = _float(context_bars[context_index].get("close"))
    context_previous = _float(context_bars[context_index - lookback].get("close"))
    close = _float(bar.get("close"))
    if min(symbol_previous, context_close, context_previous, close) <= 0:
        return False
    symbol_return = close / symbol_previous - 1
    context_return = context_close / context_previous - 1
    min_relative_strength = float(filters.get("min_relative_strength_pct") or 0)
    min_context_momentum = float(filters.get("min_context_momentum_pct") or -1)
    return symbol_return - context_return >= min_relative_strength and context_return >= min_context_momentum


def _context_regime_passes(
    index: int,
    bar: dict[str, Any],
    filters: dict[str, object],
    context_bars: list[dict[str, Any]] | None,
) -> bool:
    ma_window = int(filters.get("context_ma_window") or 0)
    if ma_window <= 0:
        return True
    if context_bars is None:
        return False
    context_by_time = {str(row.get("trade_date") or row.get("time") or ""): pos for pos, row in enumerate(context_bars)}
    context_index = context_by_time.get(str(bar.get("trade_date") or bar.get("time") or ""))
    if context_index is None or context_index + 1 < ma_window:
        return False
    context_closes = [_float(row.get("close")) for row in context_bars[: context_index + 1]]
    context_close = context_closes[-1]
    context_ma = _sma_value(context_closes, ma_window)
    if min(context_close, context_ma) <= 0:
        return False
    min_bias = float(filters.get("min_context_ma_bias_pct") or 0)
    return context_close / context_ma - 1 >= min_bias


def _self_context_regime_passes(
    bar: dict[str, Any],
    filters: dict[str, object],
    self_context_bars: list[dict[str, Any]] | None,
) -> bool:
    ma_window = int(filters.get("self_context_ma_window") or 0)
    momentum_lookback = int(filters.get("self_context_momentum_lookback") or 12)
    if ma_window <= 0 and "min_self_context_momentum_pct" not in filters:
        return True
    if not self_context_bars:
        return False
    context_index = _latest_context_index(self_context_bars, str(bar.get("trade_date") or bar.get("time") or ""))
    required = max(ma_window, momentum_lookback + 1)
    if context_index is None or context_index + 1 < required:
        return False
    context_closes = [_float(row.get("close")) for row in self_context_bars[: context_index + 1]]
    context_close = context_closes[-1]
    if context_close <= 0:
        return False
    if ma_window > 0:
        context_ma = _sma_value(context_closes, ma_window)
        min_bias = float(filters.get("min_self_context_ma_bias_pct") or 0)
        if context_ma <= 0 or context_close / context_ma - 1 < min_bias:
            return False
    min_momentum = float(filters.get("min_self_context_momentum_pct") or -1)
    if "min_self_context_momentum_pct" in filters:
        previous = context_closes[-momentum_lookback - 1]
        if previous <= 0 or context_close / previous - 1 < min_momentum:
            return False
    return True


def _sector_sync_passes(
    bar: dict[str, Any],
    filters: dict[str, object],
    sector_context_bars: list[list[dict[str, Any]]] | None,
) -> bool:
    min_count = int(filters.get("min_sector_sync_count") or 0)
    if min_count <= 0:
        return True
    if not sector_context_bars:
        return False
    lookback = int(filters.get("sector_sync_lookback") or 6)
    min_member_momentum = float(filters.get("min_sector_member_momentum_pct") or 0)
    min_sector_momentum = float(filters.get("min_sector_momentum_pct") or 0)
    momentums: list[float] = []
    signal_time = str(bar.get("trade_date") or bar.get("time") or "")
    for rows in sector_context_bars:
        context_index = _latest_context_index(rows, signal_time)
        if context_index is None or context_index < lookback:
            continue
        close = _float(rows[context_index].get("close"))
        previous = _float(rows[context_index - lookback].get("close"))
        if min(close, previous) <= 0:
            continue
        momentums.append(close / previous - 1)
    synced = [value for value in momentums if value >= min_member_momentum]
    sector_momentum = sum(momentums) / len(momentums) if momentums else 0.0
    return len(synced) >= min_count and sector_momentum >= min_sector_momentum


def _lead_context_passes(
    bar: dict[str, Any],
    filters: dict[str, object],
    lead_context_bars: list[dict[str, Any]] | None,
) -> bool:
    if not filters.get("lead_context_period"):
        return True
    if not lead_context_bars:
        return False
    signal_dt = _parse_time(str(bar.get("trade_date") or bar.get("time") or ""))
    if signal_dt is None:
        return False
    lookback_hours = float(filters.get("lead_context_lookback_hours") or 24)
    window_start = signal_dt - timedelta(hours=lookback_hours)
    min_score = float(filters.get("min_lead_context_score") or 0)
    closes = [_float(row.get("close")) for row in lead_context_bars]
    volumes = [_float(row.get("volume")) for row in lead_context_bars]
    ma_fast = _sma_series(closes, int(filters.get("lead_context_fast_ma") or 7))
    ma_slow = _sma_series(closes, int(filters.get("lead_context_slow_ma") or 13))
    ma_trend = _sma_series(closes, int(filters.get("lead_context_trend_ma") or 34))
    volume_ma = _sma_series(volumes, int(filters.get("lead_context_volume_window") or 20))
    hist = _macd_hist(closes)
    for index, row in enumerate(lead_context_bars):
        row_dt = _parse_time(str(row.get("trade_date") or row.get("time") or ""))
        if row_dt is None or row_dt < window_start or row_dt > signal_dt:
            continue
        score = _lead_context_score(index, closes, volumes, ma_fast, ma_slow, ma_trend, volume_ma, hist, filters)
        if score >= min_score:
            return True
    return False


def _lead_context_score(
    index: int,
    closes: list[float],
    volumes: list[float],
    ma_fast: list[float | None],
    ma_slow: list[float | None],
    ma_trend: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
    filters: dict[str, object],
) -> float:
    momentum_lookback = int(filters.get("lead_context_momentum_lookback") or 6)
    if index < max(34, momentum_lookback, 5):
        return -1.0
    close = closes[index]
    fast = float(ma_fast[index] or 0)
    slow = float(ma_slow[index] or 0)
    trend = float(ma_trend[index] or 0)
    volume_base = float(volume_ma[index] or 0)
    previous = closes[index - momentum_lookback]
    if min(close, fast, slow, trend, volume_base, previous) <= 0:
        return -1.0
    momentum = close / previous - 1
    min_momentum = float(filters.get("min_lead_context_momentum_pct") or 0)
    volume_ratio = volumes[index] / volume_base
    min_volume_ratio = float(filters.get("min_lead_context_volume_ratio") or 0.75)
    reclaim = close > fast > slow and slow >= trend * 0.985
    macd_recover = hist[index] > hist[index - 1] > min(hist[index - 5:index]) and hist[index] > -close * 0.006
    if not reclaim or not macd_recover or momentum < min_momentum or volume_ratio < min_volume_ratio:
        return -1.0
    return round(abs(momentum) * 300 + min(volume_ratio, 3.0) * 8, 4)


def _sector_peers(symbol: str) -> list[str]:
    symbol = symbol.upper()
    for group in MARKET_MONITOR_GROUPS:
        if str(group.get("mode") or "") != "sector":
            continue
        symbols = [str(item).upper() for item in group.get("symbols", [])]
        if symbol in symbols:
            return symbols
    return []


def _latest_context_index(context_bars: list[dict[str, Any]], signal_time: str) -> int | None:
    signal_dt = _parse_time(signal_time)
    if signal_dt is None:
        return None
    latest: int | None = None
    for index, row in enumerate(context_bars):
        row_dt = _parse_time(str(row.get("trade_date") or row.get("time") or ""))
        if row_dt is None:
            continue
        if row_dt <= signal_dt:
            latest = index
        else:
            break
    return latest


def _sma_value(values: list[float], window: int) -> float:
    if len(values) < window:
        return 0.0
    return sum(values[-window:]) / window


def _sma_series(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if window <= 0:
        return output
    running = 0.0
    for index, value in enumerate(values):
        running += value
        if index >= window:
            running -= values[index - window]
        if index >= window - 1:
            output[index] = running / window
    return output


def _macd_hist(closes: list[float]) -> list[float]:
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    dif = [a - b for a, b in zip(ema12, ema26)]
    dea = _ema(dif, 9)
    return [(d - e) * 2 for d, e in zip(dif, dea)]


def _ema(values: list[float], window: int) -> list[float]:
    if not values:
        return []
    alpha = 2 / (window + 1)
    output = [values[0]]
    for value in values[1:]:
        output.append(value * alpha + output[-1] * (1 - alpha))
    return output


def _float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _parse_time(value: str) -> datetime | None:
    text = value.strip()
    if not text:
        return None
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[: len(pattern)], pattern)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _format_signal(signal: object, strategy: str) -> dict[str, object]:
    return {
        "symbol": getattr(signal, "symbol"),
        "time": getattr(signal, "time"),
        "side": getattr(signal, "side").value,
        "price": getattr(signal, "price"),
        "quantity": getattr(signal, "quantity"),
        "reason": getattr(signal, "reason"),
        "strategy": strategy,
    }


def _period_params(period: str) -> dict[str, object]:
    if period == "30m":
        return {"max_holding_days": 3.0}
    if period == "60m":
        return {"max_holding_days": 6.0}
    return {}


def _playbook_rule(period: str, playbook: str) -> dict[str, float]:
    if playbook == "intraday_quick":
        return {
            "target_holding_days": {"15m": 2.0, "30m": 3.0, "60m": 4.0}.get(period, 3.0),
            "min_trades": {"15m": 10, "30m": 8, "60m": 5}.get(period, 6),
            "max_drawdown": {"15m": 0.06, "30m": 0.08, "60m": 0.1}.get(period, 0.1),
            "return_weight": 150.0,
            "profit_factor_weight": 2.4,
            "win_rate_weight": 4.0,
            "drawdown_weight": 16.0,
            "holding_penalty": {"15m": 2.4, "30m": 2.0, "60m": 1.6}.get(period, 1.8),
            "sample_penalty": 3.8,
        }
    if playbook == "rebound":
        return {
            "target_holding_days": {"30m": 4.0, "60m": 8.0, "day": 20.0}.get(period, 10.0),
            "min_trades": {"30m": 8, "60m": 5, "day": 6}.get(period, 6),
            "max_drawdown": {"30m": 0.1, "60m": 0.14, "day": 0.22}.get(period, 0.15),
            "return_weight": 100.0,
            "profit_factor_weight": 2.0,
            "win_rate_weight": 3.8,
            "drawdown_weight": 12.0,
            "holding_penalty": 0.8,
            "sample_penalty": 3.0,
        }
    return {
        "target_holding_days": {"day": 15.0, "60m": 6.0, "30m": 3.0}.get(period, 10.0),
        "min_trades": {"day": 8, "60m": 4, "30m": 8}.get(period, 6),
        "max_drawdown": {"day": 0.2, "60m": 0.12, "30m": 0.08}.get(period, 0.15),
        "return_weight": 100.0,
        "profit_factor_weight": 2.0,
        "win_rate_weight": 3.0,
        "drawdown_weight": 12.0,
        "holding_penalty": {"day": 0.45, "60m": 1.2, "30m": 2.0}.get(period, 1.0),
        "sample_penalty": 3.5,
    }


def _neutral_research_score() -> dict[str, object]:
    return {
        "research_score": 50.0,
        "rating": "中性",
        "components": {"tech": 50.0, "sector": 50.0, "news": 50.0, "notice": 50.0, "value": 50.0, "risk": 50.0},
    }
