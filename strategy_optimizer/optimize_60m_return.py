from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any, Callable

from app.api.data import bars as market_bars

from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods
from strategy_optimizer.period_targets import period_target
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.strategy_validator import validate_candidate


def main() -> None:
    parser = argparse.ArgumentParser(description="Karpathy-style local search for intraday short_quick_v1 return.")
    parser.add_argument("--period", choices=["30m", "60m", "day"], default="60m")
    parser.add_argument("--strategy", choices=["short_quick_v1", "main_wave_trend_v2", "main_wave_trend_v3", "main_wave_start_60m", "swing_pullback_60m", "volume_retest_60m"], default="short_quick_v1")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--trials", type=int, default=160)
    parser.add_argument("--random-symbols", type=int, default=24)
    parser.add_argument("--seed", type=int, default=20260505)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--symbol-filter", choices=["all", "strong", "elite", "ignition", "daily60", "daily60rs", "daily60rssync", "daily60rsfocus", "daily60rswide", "ultra60", "mainwave60"], default="all")
    parser.add_argument("--entry-filter-mode", choices=["any", "relative", "market", "loose", "quality", "mainwave", "mainwave_regime", "catalyst"], default="any")
    parser.add_argument("--profile", choices=["balanced", "high-return", "success-rate", "trend-hold", "breakout-chase", "stable-2pct", "high-coverage-return", "sample-high-return", "exit-tight", "momentum-burst", "60m-confirmed-swing", "60m-sample-swing", "60m-relative-continuation", "60m-frequency", "60m-runner-exit", "60m-frequency-runner", "60m-secondary-start", "60m-pullback-reclaim", "60m-pullback-risk-control", "60m-pullback-profit-runner", "60m-reversal-pullback", "60m-reversal-runner", "60m-reversal-balanced-runner", "60m-reversal-combo", "60m-volume-retest", "60m-main-wave-start", "60m-main-wave-start-wide", "ignition-continuation", "ignition-relaxed", "ignition-quality", "ignition-balanced"], default="balanced")
    parser.add_argument("--target-return", type=float, default=None)
    parser.add_argument("--target-win-rate", type=float, default=None)
    parser.add_argument("--min-closed-trades", type=float, default=None)
    parser.add_argument("--max-holding-days", type=float, default=None)
    parser.add_argument("--stop-after-targets", type=int, default=0)
    parser.add_argument("--write-best", type=Path, default=None)
    args = parser.parse_args()
    target = period_target(args.period)
    target_return = args.target_return if args.target_return is not None else target.target_return
    target_win_rate = args.target_win_rate if args.target_win_rate is not None else target.target_win_rate
    min_closed_trades = args.min_closed_trades if args.min_closed_trades is not None else target.min_closed_trades
    max_holding_days = args.max_holding_days if args.max_holding_days is not None else target.max_holding_days

    rng = random.Random(args.seed)
    symbols = _sample_symbols(args.market_cache_dir, args.period, args.random_symbols, rng, args.symbol_filter)
    load_cached_bars = _make_cached_bar_loader(symbols, args.period, args.limit)
    leaderboard = []
    target_hit_count = 0
    for trial in range(args.trials):
        candidate = _build_candidate(trial, args.period, args.strategy, symbols, rng, args.profile, args.entry_filter_mode)
        result = validate_candidate(
            candidate,
            load_cached_bars,
            None,
        )
        summary = _summary(
            result,
            candidate.params,
            target_return=target_return,
            target_win_rate=target_win_rate,
            min_closed_trades=min_closed_trades,
            max_holding_days=max_holding_days,
        )
        leaderboard.append(summary)
        if _target_met(summary, target_return, min_closed_trades, target_win_rate, max_holding_days):
            target_hit_count += 1
            if args.stop_after_targets > 0 and target_hit_count >= args.stop_after_targets:
                break

    leaderboard.sort(key=lambda row: float(row["objective_score"]), reverse=True)
    target_leaders = [
        row for row in leaderboard
        if _target_met(row, target_return, min_closed_trades, target_win_rate, max_holding_days)
    ]
    write_row = target_leaders[0] if target_leaders else (leaderboard[0] if leaderboard else None)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": f"research_only_{args.period}_return_local_search",
        "period": args.period,
        "seed": args.seed,
        "trials": len(leaderboard),
        "trials_requested": args.trials,
        "stop_after_targets": args.stop_after_targets,
        "profile": args.profile,
        "symbol_filter": args.symbol_filter,
        "entry_filter_mode": args.entry_filter_mode,
        "symbols": symbols,
        "ranking_rule": "primary average_return, then profit_factor/win_rate, with drawdown/holding/sample penalties",
        "best": leaderboard[0] if leaderboard else None,
        "target_return": target_return,
        "min_closed_trades": min_closed_trades,
        "target_win_rate": target_win_rate,
        "max_holding_days": max_holding_days,
        "target_hit_count": target_hit_count,
        "target_met": bool(target_leaders),
        "target_best": target_leaders[0] if target_leaders else None,
        "target_leaders": target_leaders[:10],
        "leaderboard": leaderboard[:50],
    }
    output_path = args.artifacts_dir / f"{args.period}_return_optimizer.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write_best and write_row:
        args.write_best.parent.mkdir(parents=True, exist_ok=True)
        args.write_best.write_text(json.dumps(_candidate_file_payload(write_row, args.write_best.stem), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "best_candidate": payload["best"]["candidate_id"] if payload["best"] else None,
        "best_average_return": payload["best"]["average_return"] if payload["best"] else None,
        "best_closed_trades": payload["best"]["closed_trades"] if payload["best"] else None,
        "trials": payload["trials"],
        "trials_requested": payload["trials_requested"],
        "target_met": payload["target_met"],
        "target_candidate": payload["target_best"]["candidate_id"] if payload["target_best"] else None,
        "target_average_return": payload["target_best"]["average_return"] if payload["target_best"] else None,
        "target_closed_trades": payload["target_best"]["closed_trades"] if payload["target_best"] else None,
        "target_win_rate": payload["target_best"]["win_rate"] if payload["target_best"] else None,
    }, ensure_ascii=False))


def _make_cached_bar_loader(
    symbols: list[str],
    period: str,
    limit: int,
    source: Callable[..., list[dict[str, Any]]] = market_bars,
) -> Callable[[str, str], list[dict[str, Any]]]:
    cache_symbols = sorted(set([*symbols, "000001.SH"]))
    cache = {
        (symbol, period): source(symbol=symbol, period=period, limit=limit)
        for symbol in cache_symbols
    }

    def load(symbol: str, requested_period: str) -> list[dict[str, Any]]:
        if requested_period != period:
            return source(symbol=symbol, period=requested_period, limit=limit)
        return cache.get((symbol, requested_period), [])

    return load


def _sample_symbols(market_cache_dir: Path, period: str, random_symbols: int, rng: random.Random, symbol_filter: str = "all") -> list[str]:
    pool = _symbols_with_periods(market_cache_dir, [period])
    if symbol_filter == "strong":
        pool = _strong_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "elite":
        pool = _elite_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "ignition":
        pool = _ignition_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "daily60":
        pool = _daily60_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "daily60rs":
        pool = _daily60_relative_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "daily60rssync":
        pool = _daily60_relative_sync_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "daily60rsfocus":
        pool = _daily60_relative_focus_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "daily60rswide":
        pool = _daily60_relative_wide_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "ultra60":
        pool = _ultra60_symbol_pool(market_cache_dir, pool)
    if symbol_filter == "mainwave60":
        pool = _mainwave60_symbol_pool(market_cache_dir, pool)
    if not pool:
        return []
    return sorted(rng.sample(pool, min(random_symbols, len(pool))))


def _strong_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 8) -> list[str]:
    scored = [
        row for symbol in symbols
        if (row := _symbol_strength_score(market_cache_dir, symbol)) is not None
    ]
    if len(scored) < min_pool_size:
        return symbols
    scored.sort(key=lambda row: float(row["score"]), reverse=True)
    keep_count = max(min_pool_size, round(len(scored) * 0.45))
    return sorted(str(row["symbol"]) for row in scored[:keep_count])


def _elite_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 6) -> list[str]:
    scored = [
        row for symbol in symbols
        if (row := _symbol_strength_score(market_cache_dir, symbol)) is not None
    ]
    if len(scored) < min_pool_size:
        return symbols
    scored.sort(key=lambda row: float(row["score"]), reverse=True)
    keep_count = max(min_pool_size, min(12, round(len(scored) * 0.25)))
    return sorted(str(row["symbol"]) for row in scored[:keep_count])


def _ignition_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 4) -> list[str]:
    scored = [
        row for symbol in symbols
        if (row := _symbol_ignition_score(market_cache_dir, symbol)) is not None
    ]
    if len(scored) < min_pool_size:
        return [str(row["symbol"]) for row in scored]
    scored.sort(key=lambda row: float(row["score"]), reverse=True)
    return sorted(str(row["symbol"]) for row in scored)


def _daily60_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 8) -> list[str]:
    scored = [
        row for symbol in symbols
        if (row := _symbol_strength_score(market_cache_dir, symbol)) is not None
    ]
    if len(scored) < min_pool_size:
        return [str(row["symbol"]) for row in scored]
    scored.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["momentum_20d"]),
            float(row["momentum_5d"]),
        ),
        reverse=True,
    )
    keep_count = max(min_pool_size, min(24, round(len(scored) * 0.35)))
    return [str(row["symbol"]) for row in scored[:keep_count]]


def _daily60_relative_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 8, context_symbol: str = "000001.SH") -> list[str]:
    context_rows = _load_period_cache_rows(market_cache_dir, context_symbol, "60m")
    context_closes = [_float(row.get("close")) for row in context_rows]
    scored = [
        row for symbol in symbols
        if symbol != context_symbol and (row := _daily60_relative_score(market_cache_dir, symbol, context_closes)) is not None
    ]
    if len(scored) < min_pool_size:
        return [str(row["symbol"]) for row in scored]
    scored.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["relative_strength_24"]),
            float(row["momentum_24"]),
        ),
        reverse=True,
    )
    keep_count = max(min_pool_size, min(24, round(len(scored) * 0.35)))
    return [str(row["symbol"]) for row in scored[:keep_count]]


def _daily60_relative_focus_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 6, context_symbol: str = "000001.SH") -> list[str]:
    context_rows = _load_period_cache_rows(market_cache_dir, context_symbol, "60m")
    context_closes = [_float(row.get("close")) for row in context_rows]
    scored = [
        row for symbol in symbols
        if symbol != context_symbol and (row := _daily60_relative_focus_score(market_cache_dir, symbol, context_closes)) is not None
    ]
    if len(scored) < min_pool_size:
        return [str(row["symbol"]) for row in scored]
    scored.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["pullback_score"]),
            float(row["relative_strength_24"]),
        ),
        reverse=True,
    )
    keep_count = max(min_pool_size, min(16, round(len(scored) * 0.25)))
    return [str(row["symbol"]) for row in scored[:keep_count]]


def _daily60_relative_sync_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 6, context_symbol: str = "000001.SH") -> list[str]:
    context_rows = _load_period_cache_rows(market_cache_dir, context_symbol, "60m")
    context_closes = [_float(row.get("close")) for row in context_rows]
    if len(context_closes) < 25 or _return_from_values(context_closes, 12) < -0.01:
        return []
    scored = [
        row for symbol in symbols
        if symbol != context_symbol and (row := _daily60_relative_sync_score(market_cache_dir, symbol, context_closes)) is not None
    ]
    sector_context = _relative_sector_context(scored)
    rows = []
    for row in scored:
        context = sector_context.get(str(row.get("sector_code") or ""), {})
        row = {**row, **context}
        if bool(row.get("sector_sync_ok")):
            rows.append(row)
    if len(rows) < min_pool_size:
        return [str(row["symbol"]) for row in rows]
    rows.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["sector_momentum_12"]),
            float(row["acceleration_6v24"]),
        ),
        reverse=True,
    )
    keep_count = max(min_pool_size, min(16, round(len(rows) * 0.35)))
    return [str(row["symbol"]) for row in rows[:keep_count]]


def _daily60_relative_wide_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 12, context_symbol: str = "000001.SH") -> list[str]:
    context_rows = _load_period_cache_rows(market_cache_dir, context_symbol, "60m")
    context_closes = [_float(row.get("close")) for row in context_rows]
    scored = [
        row for symbol in symbols
        if symbol != context_symbol and (row := _daily60_relative_score(market_cache_dir, symbol, context_closes, min_momentum_24=-0.06, min_relative_strength_24=-0.035)) is not None
    ]
    if len(scored) < min_pool_size:
        return [str(row["symbol"]) for row in scored]
    scored.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["relative_strength_24"]),
            float(row["momentum_24"]),
        ),
        reverse=True,
    )
    keep_count = max(min_pool_size, min(36, round(len(scored) * 0.55)))
    return [str(row["symbol"]) for row in scored[:keep_count]]


def _daily60_relative_sync_score(market_cache_dir: Path, symbol: str, context_closes: list[float]) -> dict[str, object] | None:
    from strategy_optimizer.rank_elite_pool import _symbol_group

    row = _daily60_relative_score(
        market_cache_dir,
        symbol,
        context_closes,
        min_momentum_24=-0.015,
        min_relative_strength_24=-0.005,
    )
    rows = _load_period_cache_rows(market_cache_dir, symbol, "60m")
    if row is None or len(rows) < 34:
        return None
    closes = [_float(item.get("close")) for item in rows]
    close = closes[-1]
    if close <= 0:
        return None
    momentum_6 = _return_from_values(closes, 6)
    momentum_12 = _return_from_values(closes, 12)
    momentum_24 = _return_from_values(closes, 24)
    ma5 = _mean(closes[-5:])
    ma13 = _mean(closes[-13:])
    ma34 = _mean(closes[-34:])
    acceleration = momentum_6 - momentum_24 * 0.25
    trend_accel_ok = momentum_6 > 0.008 and momentum_12 > -0.005 and close > ma5 > ma13 and ma13 >= ma34 * 0.99 and acceleration >= 0.0
    if not trend_accel_ok:
        return None
    group = _symbol_group(symbol)
    score = (
        float(row["score"])
        + max(momentum_6, -0.04) * 160
        + max(acceleration, -0.04) * 180
        + (8 if group["is_leader"] else 0)
    )
    return {
        **row,
        "sector_code": group["code"],
        "sector": group["name"],
        "is_leader": group["is_leader"],
        "score": round(score, 4),
        "momentum_6": round(momentum_6, 4),
        "acceleration_6v24": round(acceleration, 4),
        "trend_accel_ok": trend_accel_ok,
    }


def _relative_sector_context(rows: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        code = str(row.get("sector_code") or "")
        if code:
            grouped.setdefault(code, []).append(row)
    output: dict[str, dict[str, object]] = {}
    for code, members in grouped.items():
        synced = [row for row in members if bool(row.get("trend_accel_ok"))]
        sector_momentum = _mean([float(row.get("momentum_12") or 0) for row in members])
        output[code] = {
            "sector_sync_count": len(synced),
            "sector_sync_ok": len(synced) >= 2 and sector_momentum > 0,
            "sector_momentum_12": round(sector_momentum, 4),
        }
    return output


def _daily60_relative_focus_score(market_cache_dir: Path, symbol: str, context_closes: list[float]) -> dict[str, object] | None:
    row = _daily60_relative_score(
        market_cache_dir,
        symbol,
        context_closes,
        min_momentum_24=0.0,
        min_relative_strength_24=0.0,
    )
    rows = _load_period_cache_rows(market_cache_dir, symbol, "60m")
    if row is None or len(rows) < 40:
        return None
    closes = [_float(item.get("close")) for item in rows]
    close = closes[-1]
    high_24 = max(closes[-24:])
    low_24 = min(closes[-24:])
    if close <= 0 or high_24 <= 0 or low_24 <= 0:
        return None
    drawdown_from_high = close / high_24 - 1
    rebound_from_low = close / low_24 - 1
    pullback_score = 1.0 - abs(drawdown_from_high + 0.035) / 0.08
    if not (-0.10 <= drawdown_from_high <= -0.002 and rebound_from_low >= 0.025):
        return None
    score = float(row["score"]) + max(pullback_score, 0.0) * 10 + min(rebound_from_low, 0.12) * 40
    return {
        **row,
        "score": round(score, 4),
        "drawdown_from_high": round(drawdown_from_high, 4),
        "rebound_from_low": round(rebound_from_low, 4),
        "pullback_score": round(pullback_score, 4),
    }


def _daily60_relative_score(
    market_cache_dir: Path,
    symbol: str,
    context_closes: list[float],
    *,
    min_momentum_24: float = -0.04,
    min_relative_strength_24: float = -0.02,
) -> dict[str, object] | None:
    daily = _symbol_strength_score(market_cache_dir, symbol)
    rows = _load_period_cache_rows(market_cache_dir, symbol, "60m")
    if daily is None or len(rows) < 40 or len(context_closes) < 25:
        return None
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    if min(closes[-25:]) <= 0 or min(context_closes[-25:]) <= 0:
        return None
    momentum_12 = closes[-1] / closes[-13] - 1
    momentum_24 = closes[-1] / closes[-25] - 1
    context_momentum_12 = context_closes[-1] / context_closes[-13] - 1
    context_momentum_24 = context_closes[-1] / context_closes[-25] - 1
    relative_strength_12 = momentum_12 - context_momentum_12
    relative_strength_24 = momentum_24 - context_momentum_24
    volume_ma20 = _mean(volumes[-20:])
    volume_ratio = volumes[-1] / volume_ma20 if volume_ma20 > 0 else 0.0
    if momentum_24 < min_momentum_24 or relative_strength_24 < min_relative_strength_24:
        return None
    score = float(daily["score"]) + max(relative_strength_24, -0.02) * 180 + max(relative_strength_12, -0.02) * 90 + max(momentum_24, -0.04) * 80 + min(volume_ratio, 3.0) * 3
    return {
        "symbol": symbol,
        "score": round(score, 4),
        "daily_score": daily["score"],
        "momentum_12": round(momentum_12, 4),
        "momentum_24": round(momentum_24, 4),
        "relative_strength_12": round(relative_strength_12, 4),
        "relative_strength_24": round(relative_strength_24, 4),
        "volume_ratio": round(volume_ratio, 4),
    }


def _ultra60_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 6) -> list[str]:
    from strategy_optimizer.rank_60m_pool import rank_60m_pool

    allowed = set(symbols)
    ranked = [row for row in rank_60m_pool(market_cache_dir, top=max(len(symbols), min_pool_size)) if str(row["symbol"]) in allowed]
    if len(ranked) < min_pool_size:
        return [str(row["symbol"]) for row in ranked]
    keep_count = max(min_pool_size, min(12, round(len(ranked) * 0.35)))
    return [str(row["symbol"]) for row in ranked[:keep_count]]


def _mainwave60_symbol_pool(market_cache_dir: Path, symbols: list[str], *, min_pool_size: int = 8) -> list[str]:
    from strategy_optimizer.rank_60m_main_wave_pool import rank_60m_main_wave_pool

    allowed = set(symbols)
    ranked = [row for row in rank_60m_main_wave_pool(market_cache_dir, top=max(len(symbols), min_pool_size)) if str(row["symbol"]) in allowed]
    if len(ranked) < min_pool_size:
        return [str(row["symbol"]) for row in ranked]
    keep_count = max(min_pool_size, min(24, round(len(ranked) * 0.45)))
    return [str(row["symbol"]) for row in ranked[:keep_count]]


def _symbol_strength_score(market_cache_dir: Path, symbol: str) -> dict[str, object] | None:
    rows = _load_daily_rows(market_cache_dir, symbol)
    if len(rows) < 60:
        return None
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    close = closes[-1]
    ma20 = _mean(closes[-20:])
    ma60 = _mean(closes[-60:])
    volume_ma20 = _mean(volumes[-20:])
    if close <= 0 or ma20 <= 0 or ma60 <= 0:
        return None
    momentum_20d = close / closes[-21] - 1 if closes[-21] > 0 else 0.0
    momentum_5d = close / closes[-6] - 1 if closes[-6] > 0 else 0.0
    volume_ratio = volumes[-1] / volume_ma20 if volume_ma20 > 0 else 0.0
    above_ma20 = close > ma20
    above_ma60 = close > ma60
    if not (above_ma20 and above_ma60 and momentum_20d > 0):
        return None
    score = momentum_20d * 100 + momentum_5d * 45 + min(volume_ratio, 3.0) * 4 + (4 if ma20 > ma60 else 0)
    return {
        "symbol": symbol,
        "score": round(score, 4),
        "momentum_20d": round(momentum_20d, 4),
        "momentum_5d": round(momentum_5d, 4),
        "volume_ratio": round(volume_ratio, 4),
    }


def _symbol_ignition_score(market_cache_dir: Path, symbol: str) -> dict[str, object] | None:
    rows = _load_daily_rows(market_cache_dir, symbol)
    if len(rows) < 8:
        return None
    candidates = [_symbol_ignition_score_at(rows, index) for index in range(max(5, len(rows) - 5), len(rows))]
    ranked = [row for row in candidates if row is not None]
    if not ranked:
        return None
    ranked.sort(key=lambda row: float(row["score"]), reverse=True)
    best = ranked[0]
    return {"symbol": symbol, **best, "ignition_age_days": len(rows) - 1 - int(best["row_index"])}


def _symbol_ignition_score_at(rows: list[dict[str, object]], index: int) -> dict[str, object] | None:
    if index < 5:
        return None
    latest = rows[index]
    previous = rows[index - 5:index]
    open_price = _float(latest.get("open"))
    high = _float(latest.get("high"))
    low = _float(latest.get("low"))
    close = _float(latest.get("close"))
    volume = _float(latest.get("volume"))
    previous_volume_avg = _mean([_float(row.get("volume")) for row in previous])
    if min(open_price, high, low, close, volume, previous_volume_avg) <= 0:
        return None
    day_return = close / open_price - 1
    volume_ratio = volume / previous_volume_avg
    close_position = (close - low) / (high - low) if high > low else 0.0
    if day_return < 0.025 or volume_ratio < 1.1 or close_position < 0.58:
        return None
    score = day_return * 120 + min(volume_ratio, 4.0) * 8 + close_position * 10
    return {
        "score": round(score, 4),
        "row_index": index,
        "day_return": round(day_return, 4),
        "volume_ratio": round(volume_ratio, 4),
        "close_position": round(close_position, 4),
    }


def _load_daily_rows(market_cache_dir: Path, symbol: str) -> list[dict[str, object]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_day.json"
    return _load_json_rows(path)


def _load_period_cache_rows(market_cache_dir: Path, symbol: str, period: str) -> list[dict[str, object]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
    return _load_json_rows(path)


def _load_json_rows(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return [row for row in data if isinstance(row, dict)]


def _build_candidate(trial: int, period: str, strategy: str, symbols: list[str], rng: random.Random, profile: str, entry_filter_mode: str = "any") -> StrategyCandidate:
    if strategy == "main_wave_start_60m":
        return _build_60m_main_wave_start_candidate(trial, period, symbols, rng, profile, entry_filter_mode)
    if strategy == "swing_pullback_60m":
        return _build_60m_swing_pullback_candidate(trial, period, symbols, rng, profile, entry_filter_mode)
    if strategy == "volume_retest_60m":
        return _build_60m_volume_retest_candidate(trial, period, symbols, rng, profile, entry_filter_mode)
    if strategy in {"main_wave_trend_v2", "main_wave_trend_v3"}:
        return _build_main_wave_candidate(trial, period, symbols, rng, profile, strategy, entry_filter_mode)
    setup = rng.choice(_setup_space(profile))
    spaces = _search_spaces(profile)
    entry_shape = _entry_shape_space(profile)
    params: dict[str, Any] = {
        "breakout_lookback": rng.choice(entry_shape["breakout_lookback"]),
        "min_volume_ratio": rng.choice(entry_shape["min_volume_ratio"]),
        "target_pct": rng.choice(spaces["target_pct"]),
        "intrabar_target_enabled": rng.choice(spaces["intrabar_target_enabled"]),
        "stop_loss_pct": rng.choice(spaces["stop_loss_pct"]),
        "trailing_activation_pct": rng.choice(spaces["trailing_activation_pct"]),
        "trailing_giveback_pct": rng.choice(spaces["trailing_giveback_pct"]),
        "breakeven_activation_pct": rng.choice(spaces["breakeven_activation_pct"]),
        "breakeven_floor_pct": rng.choice(spaces["breakeven_floor_pct"]),
        "momentum_exit_min_return_pct": rng.choice(spaces["momentum_exit_min_return_pct"]),
        "exit_mode": rng.choice(spaces["exit_mode"]),
        "max_hold_bars": rng.choice(spaces["max_hold_bars"]),
        "runner_min_bars": rng.choice(spaces.get("runner_min_bars", [0])),
        "runner_max_hold_bars": rng.choice(spaces.get("runner_max_hold_bars", [0])),
        "pullback_lookback": rng.choice(spaces["pullback_lookback"]),
        "pullback_ma_pct": rng.choice(spaces["pullback_ma_pct"]),
        "momentum_lookback": rng.choice(spaces["momentum_lookback"]),
        "min_momentum_pct": rng.choice(spaces["min_momentum_pct"]),
        "max_momentum_pct": rng.choice(spaces["max_momentum_pct"]),
        "min_macd_hist_pct": rng.choice(spaces["min_macd_hist_pct"]),
        "allow_soft_trend": rng.choice(spaces["allow_soft_trend"]),
        "retest_lookback": rng.choice(spaces["retest_lookback"]),
        "retest_tolerance_pct": rng.choice(spaces["retest_tolerance_pct"]),
        "secondary_start_enabled": rng.choice(spaces.get("secondary_start_enabled", [False])),
        "secondary_start_lookback": rng.choice(spaces.get("secondary_start_lookback", [12])),
        "secondary_pullback_pct": rng.choice(spaces.get("secondary_pullback_pct", [0.035])),
        "secondary_min_rebound_pct": rng.choice(spaces.get("secondary_min_rebound_pct", [0.006])),
        "ignition_lookback_sessions": rng.choice(spaces.get("ignition_lookback_sessions", [0])),
        "min_ignition_return_pct": rng.choice(spaces.get("min_ignition_return_pct", [0.0])),
        "min_ignition_volume_ratio": rng.choice(spaces.get("min_ignition_volume_ratio", [0.0])),
        "max_bars_after_ignition": rng.choice(spaces.get("max_bars_after_ignition", [0])),
        "entry_filters": rng.choice(_entry_filter_space(entry_filter_mode)),
        **setup,
    }
    candidate_id = f"karpathy_{period}_{profile.replace('-', '_')}_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"{period}收益率局部搜索 short_quick_v1 profile={profile} trial={trial}",
        strategy="short_quick_v1",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _build_60m_main_wave_start_candidate(
    trial: int,
    period: str,
    symbols: list[str],
    rng: random.Random,
    profile: str,
    entry_filter_mode: str = "any",
) -> StrategyCandidate:
    wide = profile == "60m-main-wave-start-wide"
    params = {
        "breakout_lookback": rng.choice([8, 10, 12, 16, 20, 24] if wide else [12, 16, 20, 24, 32]),
        "compression_lookback": rng.choice([4, 5, 6, 8, 10] if wide else [5, 6, 8, 10, 12]),
        "max_compression_pct": rng.choice([0.08, 0.10, 0.13, 0.16, 0.22] if wide else [0.06, 0.08, 0.10, 0.13, 0.16]),
        "min_breakout_pct": rng.choice([-0.004, 0.0, 0.004, 0.008] if wide else [0.0, 0.004, 0.008, 0.012]),
        "volume_window": rng.choice([10, 15, 20, 30]),
        "min_volume_ratio": rng.choice([0.75, 0.85, 0.95, 1.05, 1.15] if wide else [0.85, 0.95, 1.05, 1.15, 1.3]),
        "ma_alignment_tolerance_pct": rng.choice([0.0, 0.004, 0.008, 0.012] if wide else [0.0, 0.003]),
        "min_ma13_slope": rng.choice([-0.001, 0.0, 0.001, 0.002] if wide else [0.0, 0.001, 0.002, 0.004]),
        "min_ma34_slope": rng.choice([-0.004, -0.002, 0.0, 0.001] if wide else [-0.002, 0.0, 0.001, 0.002]),
        "min_macd_hist_pct": rng.choice([-0.01, -0.006, -0.003, -0.001] if wide else [-0.006, -0.003, -0.001, 0.0]),
        "min_close_position": rng.choice([0.48, 0.52, 0.56, 0.60] if wide else [0.56, 0.58, 0.62]),
        "confirmation_lookback": rng.choice([2, 3, 4, 5, 6] if wide else [3, 4, 5]),
        "retest_tolerance_pct": rng.choice([0.01, 0.016, 0.022, 0.03]),
        "max_failed_retest_pct": rng.choice([0.012, 0.018, 0.026, 0.035]),
        "confirmation_breakout_pct": rng.choice([-0.002, 0.0, 0.003, 0.006] if wide else [0.0, 0.003, 0.006]),
        "semi_confirmation_enabled": rng.choice([False, True] if wide else [False]),
        "min_hold_above_breakout_bars": rng.choice([1, 2, 3]),
        "continuation_entry_enabled": rng.choice([False, True] if wide else [False]),
        "continuation_lookback": rng.choice([2, 3, 4, 5]),
        "continuation_min_gain_pct": rng.choice([0.012, 0.018, 0.026, 0.035]),
        "continuation_max_pullback_pct": rng.choice([0.026, 0.035, 0.05, 0.065]),
        "target_pct": rng.choice([0.05, 0.065, 0.08, 0.095, 0.11] if wide else [0.065, 0.08, 0.095, 0.11, 0.13]),
        "stop_loss_pct": rng.choice([0.014, 0.018, 0.024, 0.032]),
        "trailing_activation_pct": rng.choice([0.035, 0.05, 0.065, 0.08]),
        "trailing_giveback_pct": rng.choice([0.012, 0.018, 0.026, 0.035]),
        "breakeven_activation_pct": rng.choice([0.018, 0.03, 0.045]),
        "breakeven_floor_pct": rng.choice([0.0, 0.006, 0.012]),
        "early_failure_bars": rng.choice([0, 2, 3, 4, 5]),
        "early_failure_return_pct": rng.choice([-0.012, -0.006, 0.0, 0.004]),
        "early_failure_peak_pct": rng.choice([0.012, 0.018, 0.026, 0.035]),
        "profit_lock_activation_pct": rng.choice([0.0, 0.035, 0.05, 0.065, 0.08]),
        "profit_lock_floor_pct": rng.choice([0.006, 0.012, 0.018, 0.026, 0.035]),
        "max_hold_bars": rng.choice([6, 8, 10, 12, 16] if wide else [8, 10, 12, 16, 20]),
        "entry_filters": rng.choice(_entry_filter_space(entry_filter_mode)),
    }
    candidate_id = f"karpathy_{period}_main_wave_start_60m_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"{period}收益率局部搜索 main_wave_start_60m profile={profile} trial={trial}",
        strategy="main_wave_start_60m",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _build_60m_swing_pullback_candidate(
    trial: int,
    period: str,
    symbols: list[str],
    rng: random.Random,
    profile: str,
    entry_filter_mode: str = "any",
) -> StrategyCandidate:
    strict = profile in {"60m-reversal-pullback", "60m-reversal-runner", "60m-reversal-balanced-runner"}
    runner = profile == "60m-reversal-runner"
    balanced_runner = profile == "60m-reversal-balanced-runner"
    combo = profile == "60m-reversal-combo"
    params = {
        "volume_window": rng.choice([10, 15, 20, 30]),
        "daily_trend_mode": rng.choice(["strict", "loose"] if runner else ["strict", "loose", "price_above_ma60"]),
        "min_daily_momentum_pct": rng.choice([0.015, 0.03, 0.045, 0.06] if runner else [0.0, 0.015, 0.03, 0.045]),
        "min_volume_ratio": rng.choice([0.85, 0.95, 1.05, 1.2] if strict else [0.75, 0.9, 1.05]),
        "min_ma77_ratio": rng.choice([0.965, 0.975, 0.985, 0.995]),
        "min_ma77_slope": rng.choice([-0.004, -0.002, 0.0, 0.002]),
        "pullback_lookback": rng.choice([3, 5, 8, 10, 12]),
        "pullback_ma_pct": rng.choice([0.018, 0.026, 0.035, 0.05]),
        "max_chase_pct": rng.choice([0.026, 0.035, 0.05, 0.065]),
        "min_macd_recover_bars": rng.choice([1, 2, 3, 4]),
        "macd_floor_pct": rng.choice([-0.01, -0.006, -0.003, 0.0]),
        "min_close_position": rng.choice([0.46, 0.52, 0.58, 0.64]),
        "reversal_confirm_enabled": rng.choice([True] if strict else [False, True]),
        "reversal_volume_ratio": rng.choice([1.0, 1.1, 1.2, 1.35]),
        "reversal_close_above_prior_high_pct": rng.choice([-0.006, 0.0, 0.004]),
        "reclaim_entry_enabled": rng.choice([True] if combo else [False]),
        "reclaim_lookback": rng.choice([3, 4, 6, 8]),
        "reclaim_ma_pct": rng.choice([0.012, 0.018, 0.026, 0.035]),
        "reclaim_min_momentum_pct": rng.choice([0.0, 0.004, 0.008, 0.012]),
        "reclaim_volume_ratio": rng.choice([0.85, 0.95, 1.05, 1.15]),
        "target_pct": rng.choice([0.08, 0.095, 0.11, 0.13] if runner else ([0.065, 0.08, 0.095, 0.11] if balanced_runner else [0.05, 0.065, 0.08, 0.095, 0.11])),
        "stop_loss_pct": rng.choice([0.012, 0.016, 0.022, 0.026] if runner else [0.012, 0.016, 0.022, 0.03]),
        "trailing_activation_pct": rng.choice([0.05, 0.065, 0.08, 0.10] if runner else ([0.035, 0.05, 0.065, 0.08] if balanced_runner else [0.024, 0.035, 0.05, 0.065])),
        "trailing_giveback_pct": rng.choice([0.012, 0.018, 0.026, 0.035] if runner else ([0.012, 0.018, 0.026] if balanced_runner else [0.008, 0.012, 0.018, 0.026])),
        "time_stop_bars": rng.choice([6, 8, 10, 12, 16] if runner else ([5, 6, 8, 10, 12] if balanced_runner else [4, 6, 8, 10, 12])),
        "min_profit_after_time_pct": rng.choice([0.006, 0.012, 0.02, 0.03] if runner else ([0.0, 0.006, 0.012] if balanced_runner else [0.0, 0.006, 0.012, 0.02])),
        "macd_exit_floor_pct": rng.choice([-0.01, -0.006, -0.003]),
        "max_hold_bars": rng.choice([10, 12, 16, 20, 24] if runner else ([8, 10, 12, 16, 20] if balanced_runner else [6, 8, 10, 12, 16])),
        "entry_filters": rng.choice(_entry_filter_space(entry_filter_mode)),
    }
    candidate_id = f"karpathy_{period}_swing_pullback_60m_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"{period}收益率局部搜索 swing_pullback_60m profile={profile} trial={trial}",
        strategy="swing_pullback_60m",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _build_60m_volume_retest_candidate(
    trial: int,
    period: str,
    symbols: list[str],
    rng: random.Random,
    profile: str,
    entry_filter_mode: str = "any",
) -> StrategyCandidate:
    params = {
        "breakout_lookback": rng.choice([12, 16, 20, 24, 32]),
        "retest_lookback": rng.choice([3, 4, 5, 6, 8]),
        "volume_window": rng.choice([10, 15, 20, 30]),
        "min_breakout_pct": rng.choice([0.0, 0.004, 0.008, 0.012]),
        "min_breakout_volume_ratio": rng.choice([0.95, 1.1, 1.25, 1.45]),
        "retest_tolerance_pct": rng.choice([0.012, 0.018, 0.026, 0.035]),
        "max_failed_retest_pct": rng.choice([0.008, 0.012, 0.018, 0.026]),
        "restart_breakout_pct": rng.choice([-0.002, 0.0, 0.003, 0.006]),
        "min_restart_volume_ratio": rng.choice([0.75, 0.9, 1.05, 1.2]),
        "min_restart_body_pct": rng.choice([0.0, 0.003, 0.006, 0.01]),
        "min_retest_rebound_pct": rng.choice([0.0, 0.008, 0.014, 0.022]),
        "min_retest_close_hold_pct": rng.choice([-0.018, -0.01, -0.004, 0.0]),
        "ma_alignment_tolerance_pct": rng.choice([0.0, 0.004, 0.008, 0.012]),
        "min_ma13_slope": rng.choice([-0.003, -0.001, 0.0, 0.001]),
        "min_close_position": rng.choice([0.46, 0.52, 0.58, 0.64]),
        "min_macd_hist_pct": rng.choice([-0.01, -0.006, -0.003, 0.0]),
        "target_pct": rng.choice([0.05, 0.065, 0.08, 0.095, 0.11]),
        "stop_loss_pct": rng.choice([0.012, 0.016, 0.022, 0.03]),
        "trailing_activation_pct": rng.choice([0.024, 0.035, 0.05, 0.065]),
        "trailing_giveback_pct": rng.choice([0.008, 0.012, 0.018, 0.026]),
        "time_stop_bars": rng.choice([4, 6, 8, 10, 12]),
        "max_hold_bars": rng.choice([6, 8, 10, 12, 16]),
        "entry_filters": rng.choice(_entry_filter_space(entry_filter_mode)),
    }
    candidate_id = f"karpathy_{period}_volume_retest_60m_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"{period}收益率局部搜索 volume_retest_60m profile={profile} trial={trial}",
        strategy="volume_retest_60m",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _build_main_wave_candidate(
    trial: int,
    period: str,
    symbols: list[str],
    rng: random.Random,
    profile: str,
    strategy: str,
    entry_filter_mode: str = "any",
) -> StrategyCandidate:
    if period == "day":
        return _build_day_main_wave_candidate(trial, symbols, rng, profile, strategy, entry_filter_mode)
    high_return = profile in {"high-return", "trend-hold", "breakout-chase"}
    if profile == "breakout-chase":
        quality_space = [62, 66, 70, 74]
        pullback_space = [4, 6, 8, 12]
        breakout_space = [12, 18, 24, 36]
        max_holding_space = [1.5, 2.5, 3.5]
    else:
        quality_space = [66, 70, 74, 78] if high_return else [72, 76, 80]
        pullback_space = [8, 12, 16, 20]
        breakout_space = [24, 36, 48, 72]
        max_holding_space = [3.0, 5.0, 8.0] if high_return else [2.0, 3.0, 5.0]
    params: dict[str, Any] = {
        "pullback_window": rng.choice(pullback_space),
        "volume_window": rng.choice([10, 15, 20, 30]),
        "breakout_lookback": rng.choice(breakout_space),
        "support_tolerance": rng.choice([0.006, 0.01, 0.016, 0.026] if profile == "breakout-chase" else [0.008, 0.014, 0.022, 0.032]),
        "reclaim_volume_multiplier": rng.choice([0.8, 0.9, 1.0, 1.12] if profile == "breakout-chase" else [0.9, 1.0, 1.12, 1.25]),
        "stop_loss_pct": rng.choice([0.018, 0.024, 0.032, 0.045] if profile == "breakout-chase" else [0.024, 0.032, 0.045, 0.06]),
        "intraday_trailing_activation_pct": rng.choice([0.045, 0.06, 0.08, 0.11] if profile == "breakout-chase" else [0.035, 0.05, 0.07, 0.09]),
        "intraday_trailing_giveback_pct": rng.choice([0.018, 0.026, 0.04, 0.06] if profile == "breakout-chase" else [0.018, 0.026, 0.035, 0.05]),
        "intraday_momentum_exit_min_bars": rng.choice([1, 2, 4, 6] if profile == "breakout-chase" else [2, 4, 6, 10]),
        "min_quality_score": rng.choice(quality_space),
        "long_ma_fast_window": rng.choice([21, 34, 55] if profile == "breakout-chase" else [34, 55, 77]),
        "long_ma_slow_window": rng.choice([34, 55, 77] if profile == "breakout-chase" else [55, 77, 99]),
        "min_setup_bars": rng.choice([45, 60, 75] if profile == "breakout-chase" else [70, 90, 110]),
        "max_holding_days": rng.choice(max_holding_space),
        "intraday_mode": True,
        "entry_filters": rng.choice(_entry_filter_space(entry_filter_mode)),
    }
    if int(params["long_ma_slow_window"]) <= int(params["long_ma_fast_window"]):
        params["long_ma_slow_window"] = int(params["long_ma_fast_window"]) + 22
    candidate_id = f"karpathy_{period}_main_wave_v3_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"{period}收益率局部搜索 main_wave_trend_v3 profile={profile} trial={trial}",
        strategy="main_wave_trend_v3",
        playbook="intraday_quick",
        periods=[period],
        symbols=symbols,
        params=params,
    )


def _build_day_main_wave_candidate(
    trial: int,
    symbols: list[str],
    rng: random.Random,
    profile: str,
    strategy: str,
    entry_filter_mode: str,
) -> StrategyCandidate:
    high_return = profile in {"high-return", "high-coverage-return", "trend-hold", "breakout-chase"}
    params: dict[str, Any] = {
        "pullback_window": rng.choice([6, 8, 12, 16] if high_return else [8, 12, 16, 20]),
        "volume_window": rng.choice([10, 15, 20, 30]),
        "breakout_lookback": rng.choice([24, 36, 48, 60, 72]),
        "support_tolerance": rng.choice([0.008, 0.014, 0.022, 0.032]),
        "reclaim_volume_multiplier": rng.choice([0.9, 1.0, 1.12, 1.25]),
        "stop_loss_pct": rng.choice([0.024, 0.032, 0.045, 0.06]),
        "max_holding_days": rng.choice([5.0, 7.0, 10.0]),
        "long_ma_fast_window": rng.choice([34, 55, 77]),
        "long_ma_slow_window": rng.choice([55, 77, 99]),
        "min_setup_bars": rng.choice([70, 90, 110]),
        "entry_filters": rng.choice(_entry_filter_space(entry_filter_mode)),
    }
    if strategy == "main_wave_trend_v3":
        params["min_quality_score"] = rng.choice([66, 70, 74, 78, 82] if high_return else [74, 78, 82])
    if int(params["long_ma_slow_window"]) <= int(params["long_ma_fast_window"]):
        params["long_ma_slow_window"] = int(params["long_ma_fast_window"]) + 22
    candidate_id = f"karpathy_day_main_wave_{trial:04d}"
    return StrategyCandidate(
        id=candidate_id,
        description=f"day收益率局部搜索 {strategy} profile={profile} trial={trial}",
        strategy=strategy,
        playbook="main_wave_swing",
        periods=["day"],
        symbols=symbols,
        params=params,
    )


def _search_spaces(profile: str) -> dict[str, list[float | int]]:
    if profile == "60m-pullback-profit-runner":
        return {
            "target_pct": [0.08, 0.095, 0.11, 0.13],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.014, 0.018, 0.022, 0.03],
            "trailing_activation_pct": [0.045, 0.06, 0.08, 0.10],
            "trailing_giveback_pct": [0.018, 0.026, 0.035, 0.045],
            "breakeven_activation_pct": [0.024, 0.035, 0.05],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.024, 0.04, 0.055, 0.07],
            "exit_mode": ["runner"],
            "max_hold_bars": [8, 10, 12, 16],
            "runner_min_bars": [3, 4, 5, 6],
            "runner_max_hold_bars": [12, 16, 20, 24],
            "pullback_lookback": [5, 8, 10, 12],
            "pullback_ma_pct": [0.018, 0.026, 0.035, 0.05],
            "momentum_lookback": [3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.004, 0.008],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.006, 0.01, 0.016, 0.024],
            "secondary_start_enabled": [False],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-pullback-risk-control":
        return {
            "target_pct": [0.032, 0.04, 0.05, 0.065],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.006, 0.008, 0.01, 0.014],
            "trailing_activation_pct": [0.014, 0.018, 0.024, 0.03],
            "trailing_giveback_pct": [0.004, 0.006, 0.008, 0.012],
            "breakeven_activation_pct": [0.006, 0.01, 0.014, 0.018],
            "breakeven_floor_pct": [0.0, 0.003, 0.006],
            "momentum_exit_min_return_pct": [0.0, 0.004, 0.008, 0.012],
            "exit_mode": ["managed", "runner"],
            "max_hold_bars": [3, 4, 5, 6, 8],
            "runner_min_bars": [1, 2],
            "runner_max_hold_bars": [5, 6, 8, 10],
            "pullback_lookback": [5, 8, 10, 12],
            "pullback_ma_pct": [0.018, 0.026, 0.035, 0.05],
            "momentum_lookback": [3, 5, 8],
            "min_momentum_pct": [-0.01, -0.004, 0.0, 0.004],
            "max_momentum_pct": [0.08, 0.12, 0.18, 0.28],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.006, 0.01, 0.016, 0.024],
            "secondary_start_enabled": [False],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-pullback-reclaim":
        return {
            "target_pct": [0.04, 0.05, 0.065, 0.08],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.01, 0.014, 0.018, 0.024],
            "trailing_activation_pct": [0.024, 0.03, 0.04, 0.055],
            "trailing_giveback_pct": [0.008, 0.012, 0.018, 0.026],
            "breakeven_activation_pct": [0.012, 0.018, 0.03],
            "breakeven_floor_pct": [0.0, 0.004, 0.008, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.008, 0.016, 0.024],
            "exit_mode": ["runner", "managed"],
            "max_hold_bars": [5, 6, 8, 10],
            "runner_min_bars": [1, 2, 3],
            "runner_max_hold_bars": [8, 10, 12, 16],
            "pullback_lookback": [5, 8, 10, 12],
            "pullback_ma_pct": [0.018, 0.026, 0.035, 0.05],
            "momentum_lookback": [3, 5, 8],
            "min_momentum_pct": [-0.01, -0.004, 0.0, 0.004],
            "max_momentum_pct": [0.08, 0.12, 0.18, 0.28],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.006, 0.01, 0.016, 0.024],
            "secondary_start_enabled": [False],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-secondary-start":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.095],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.012, 0.016, 0.022, 0.03],
            "trailing_activation_pct": [0.03, 0.04, 0.055, 0.07],
            "trailing_giveback_pct": [0.012, 0.018, 0.024, 0.032],
            "breakeven_activation_pct": [0.0, 0.018, 0.03, 0.04],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024, 0.04],
            "exit_mode": ["runner", "managed"],
            "max_hold_bars": [6, 8, 10, 12],
            "runner_min_bars": [1, 2, 3, 4],
            "runner_max_hold_bars": [10, 12, 16, 20],
            "pullback_lookback": [1, 2, 3, 5, 8],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [2, 3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.004, 0.008, 0.012],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018, 0.026],
            "secondary_start_enabled": [True],
            "secondary_start_lookback": [8, 10, 12, 16],
            "secondary_pullback_pct": [0.02, 0.03, 0.04, 0.055],
            "secondary_min_rebound_pct": [0.004, 0.006, 0.01, 0.014],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-frequency-runner":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.095],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.012, 0.016, 0.022, 0.03],
            "trailing_activation_pct": [0.03, 0.04, 0.055, 0.07],
            "trailing_giveback_pct": [0.012, 0.018, 0.024, 0.032],
            "breakeven_activation_pct": [0.0, 0.018, 0.03, 0.04],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024, 0.04],
            "exit_mode": ["runner"],
            "max_hold_bars": [6, 8, 10, 12],
            "runner_min_bars": [1, 2, 3, 4],
            "runner_max_hold_bars": [10, 12, 16, 20],
            "pullback_lookback": [0, 1, 2, 3, 5],
            "pullback_ma_pct": [0.0, 0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.004, 0.008, 0.012],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018, 0.026],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-runner-exit":
        return {
            "target_pct": [0.065, 0.08, 0.095, 0.11, 0.13],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.016, 0.022, 0.03, 0.04],
            "trailing_activation_pct": [0.045, 0.06, 0.08, 0.10],
            "trailing_giveback_pct": [0.018, 0.026, 0.035, 0.045],
            "breakeven_activation_pct": [0.024, 0.035, 0.05],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.018, 0.03, 0.045, 0.06],
            "exit_mode": ["runner"],
            "max_hold_bars": [10, 12, 16, 20],
            "runner_min_bars": [3, 4, 6, 8],
            "runner_max_hold_bars": [16, 20, 24],
            "pullback_lookback": [0, 1, 2, 3, 5],
            "pullback_ma_pct": [0.0, 0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.004, 0.008, 0.012],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018, 0.026],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-frequency":
        return {
            "target_pct": [0.04, 0.05, 0.065, 0.08],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.012, 0.016, 0.022, 0.03],
            "trailing_activation_pct": [0.024, 0.035, 0.05, 0.065],
            "trailing_giveback_pct": [0.01, 0.014, 0.02, 0.028],
            "breakeven_activation_pct": [0.0, 0.018, 0.03],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.006, 0.012, 0.024],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [6, 8, 10, 12, 16],
            "pullback_lookback": [0, 1, 2, 3, 5],
            "pullback_ma_pct": [0.0, 0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.004, 0.008, 0.012],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018, 0.026],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-relative-continuation":
        return {
            "target_pct": [0.065, 0.08, 0.095, 0.11],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.016, 0.022, 0.03, 0.04],
            "trailing_activation_pct": [0.035, 0.05, 0.065, 0.08],
            "trailing_giveback_pct": [0.012, 0.018, 0.026, 0.035],
            "breakeven_activation_pct": [0.0, 0.018, 0.03, 0.045],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024, 0.04],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 10, 12, 16, 20],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [2, 3, 5, 8],
            "min_momentum_pct": [0.0, 0.006, 0.012, 0.02],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.004, -0.002, 0.0, 0.001],
            "allow_soft_trend": [True],
            "retest_lookback": [2, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "60m-sample-swing":
        return {
            "target_pct": [0.065, 0.08, 0.095, 0.11],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.018, 0.024, 0.032, 0.045],
            "trailing_activation_pct": [0.04, 0.055, 0.07, 0.09],
            "trailing_giveback_pct": [0.014, 0.022, 0.032, 0.045],
            "breakeven_activation_pct": [0.0, 0.018, 0.03, 0.045],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024, 0.04],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [10, 12, 16, 20, 24],
            "pullback_lookback": [0, 2, 3, 5, 8],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 3, 5, 8, 10],
            "min_momentum_pct": [-0.002, 0.0, 0.006, 0.012, 0.018],
            "max_momentum_pct": [0.18, 0.28, 0.4, 0.55],
            "min_macd_hist_pct": [-0.004, -0.002, 0.0, 0.001],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
            "ignition_lookback_sessions": [0, 1, 2],
            "min_ignition_return_pct": [0.0, 0.02, 0.035],
            "min_ignition_volume_ratio": [0.0, 1.05, 1.25],
            "max_bars_after_ignition": [0, 8, 12, 16, 20],
        }
    if profile == "60m-confirmed-swing":
        return {
            "target_pct": [0.065, 0.08, 0.095, 0.11],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.018, 0.024, 0.032, 0.04],
            "trailing_activation_pct": [0.05, 0.065, 0.08, 0.10],
            "trailing_giveback_pct": [0.018, 0.026, 0.035, 0.045],
            "breakeven_activation_pct": [0.018, 0.03, 0.045],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.018, 0.032, 0.05],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [12, 16, 20, 24],
            "pullback_lookback": [2, 3, 5, 8],
            "pullback_ma_pct": [0.006, 0.014, 0.024],
            "momentum_lookback": [3, 5, 8, 10],
            "min_momentum_pct": [0.006, 0.012, 0.018, 0.025],
            "max_momentum_pct": [0.18, 0.28, 0.4, 0.55],
            "min_macd_hist_pct": [-0.002, 0.0, 0.001],
            "allow_soft_trend": [False, True],
            "retest_lookback": [0, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
            "ignition_lookback_sessions": [0, 1, 2],
            "min_ignition_return_pct": [0.0, 0.025, 0.04],
            "min_ignition_volume_ratio": [0.0, 1.1, 1.35],
            "max_bars_after_ignition": [0, 8, 12, 16],
        }
    if profile == "ignition-balanced":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.014, 0.018, 0.024, 0.032],
            "trailing_activation_pct": [0.028, 0.04, 0.055, 0.07],
            "trailing_giveback_pct": [0.012, 0.018, 0.024, 0.032],
            "breakeven_activation_pct": [0.012, 0.018, 0.03],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.006, 0.012, 0.024, 0.04],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [6, 8, 10, 12, 16, 20],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.002, 0.0, 0.006, 0.012],
            "max_momentum_pct": [0.10, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.006, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "ignition-quality":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.012, 0.016, 0.022, 0.03],
            "trailing_activation_pct": [0.03, 0.04, 0.055, 0.07],
            "trailing_giveback_pct": [0.01, 0.014, 0.02, 0.028],
            "breakeven_activation_pct": [0.012, 0.018, 0.03],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.012, 0.024, 0.04],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [6, 8, 10, 12, 16],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024],
            "momentum_lookback": [2, 3, 5, 8],
            "min_momentum_pct": [0.0, 0.006, 0.012, 0.02],
            "max_momentum_pct": [0.10, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
            "ignition_lookback_sessions": [0],
            "min_ignition_return_pct": [0.0],
            "min_ignition_volume_ratio": [0.0],
            "max_bars_after_ignition": [0],
        }
    if profile == "ignition-relaxed":
        return {
            "target_pct": [0.04, 0.05, 0.065, 0.08],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.016, 0.022, 0.03, 0.04],
            "trailing_activation_pct": [0.024, 0.035, 0.05, 0.065],
            "trailing_giveback_pct": [0.012, 0.018, 0.026, 0.035],
            "breakeven_activation_pct": [0.0, 0.018, 0.03],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 12, 16, 20, 24],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.006, 0.0, 0.006, 0.012],
            "max_momentum_pct": [0.10, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.008, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
            "ignition_lookback_sessions": [0, 1],
            "min_ignition_return_pct": [0.0, 0.025],
            "min_ignition_volume_ratio": [0.0, 1.1],
            "max_bars_after_ignition": [0, 8, 12, 16],
        }
    if profile == "ignition-continuation":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.018, 0.024, 0.032, 0.04],
            "trailing_activation_pct": [0.035, 0.05, 0.065, 0.08],
            "trailing_giveback_pct": [0.012, 0.018, 0.026, 0.035],
            "breakeven_activation_pct": [0.018, 0.03, 0.045],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.012, 0.024, 0.04],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 12, 16, 20],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024],
            "momentum_lookback": [2, 3, 5, 8],
            "min_momentum_pct": [0.0, 0.006, 0.012, 0.025],
            "max_momentum_pct": [0.12, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
            "ignition_lookback_sessions": [1, 2, 3],
            "min_ignition_return_pct": [0.025, 0.04, 0.055, 0.07],
            "min_ignition_volume_ratio": [1.1, 1.35, 1.6, 2.0],
            "max_bars_after_ignition": [4, 8, 12, 16],
        }
    if profile == "momentum-burst":
        return {
            "target_pct": [0.065, 0.08, 0.10, 0.12],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.018, 0.024, 0.032, 0.04],
            "trailing_activation_pct": [0.04, 0.055, 0.075, 0.10],
            "trailing_giveback_pct": [0.014, 0.022, 0.032, 0.045],
            "breakeven_activation_pct": [0.018, 0.03, 0.045],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.018, 0.032, 0.05],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 12, 16, 20],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024],
            "momentum_lookback": [2, 3, 5, 8],
            "min_momentum_pct": [0.006, 0.012, 0.025, 0.04],
            "max_momentum_pct": [0.18, 0.28, 0.4, 0.6],
            "min_macd_hist_pct": [-0.002, 0.0, 0.001],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
        }
    if profile == "exit-tight":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.014, 0.018, 0.024, 0.032],
            "trailing_activation_pct": [0.024, 0.035, 0.05, 0.065],
            "trailing_giveback_pct": [0.008, 0.012, 0.018, 0.026],
            "breakeven_activation_pct": [0.012, 0.018, 0.024, 0.035],
            "breakeven_floor_pct": [0.0, 0.006, 0.012, 0.018],
            "momentum_exit_min_return_pct": [0.0, 0.006, 0.012, 0.024],
            "exit_mode": ["managed"],
            "max_hold_bars": [6, 8, 10, 12, 16],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.006, 0.012],
            "max_momentum_pct": [0.10, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.006, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
        }
    if profile == "sample-high-return":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.016, 0.022, 0.03, 0.04],
            "trailing_activation_pct": [0.035, 0.05, 0.065, 0.08],
            "trailing_giveback_pct": [0.012, 0.018, 0.026, 0.035],
            "breakeven_activation_pct": [0.0, 0.018, 0.03],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024, 0.04],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 12, 16, 20, 24],
            "pullback_lookback": [0, 2, 3, 5],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 2, 3, 5, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.006, 0.012],
            "max_momentum_pct": [0.10, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.006, -0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 2, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
        }
    if profile == "high-coverage-return":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.018, 0.024, 0.03, 0.04],
            "trailing_activation_pct": [0.035, 0.05, 0.065],
            "trailing_giveback_pct": [0.012, 0.018, 0.026],
            "breakeven_activation_pct": [0.0, 0.024, 0.035],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.024],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [12, 16, 24, 32],
            "pullback_lookback": [0, 3, 5, 8],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [0, 3, 5, 8],
            "min_momentum_pct": [0.0, 0.006, 0.012, 0.025],
            "max_momentum_pct": [0.10, 0.18, 0.28, 0.4],
            "min_macd_hist_pct": [-0.004, -0.002, 0.0],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
        }
    if profile == "stable-2pct":
        return {
            "target_pct": [0.035, 0.05, 0.065, 0.08],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.012, 0.016, 0.022, 0.03],
            "trailing_activation_pct": [0.024, 0.035, 0.05, 0.065],
            "trailing_giveback_pct": [0.012, 0.018, 0.026, 0.035],
            "breakeven_activation_pct": [0.0, 0.024, 0.035],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.012, 0.018, 0.032],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 12, 16, 24],
            "pullback_lookback": [0, 3, 5, 8],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [3, 5, 8, 12],
            "min_momentum_pct": [0.006, 0.012, 0.025],
            "max_momentum_pct": [0.08, 0.12, 0.18, 0.28],
            "min_macd_hist_pct": [-0.002, 0.0, 0.001],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
        }
    if profile == "breakout-chase":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10, 0.12],
            "intrabar_target_enabled": [True],
            "stop_loss_pct": [0.012, 0.016, 0.022, 0.03],
            "trailing_activation_pct": [0.04, 0.055, 0.075, 0.10],
            "trailing_giveback_pct": [0.014, 0.022, 0.032, 0.045],
            "breakeven_activation_pct": [0.0, 0.024, 0.04],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.018, 0.032, 0.05],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [8, 12, 16, 24],
            "pullback_lookback": [0, 3, 5, 8],
            "pullback_ma_pct": [0.006, 0.014, 0.024, 0.04],
            "momentum_lookback": [3, 5, 8, 12],
            "min_momentum_pct": [0.012, 0.025, 0.04],
            "max_momentum_pct": [0.12, 0.18, 0.28],
            "min_macd_hist_pct": [-0.002, 0.0, 0.001],
            "allow_soft_trend": [True],
            "retest_lookback": [0, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
        }
    if profile == "high-return":
        return {
            "target_pct": [0.08, 0.095, 0.11, 0.14],
            "intrabar_target_enabled": [False, True],
            "stop_loss_pct": [0.024, 0.03, 0.04, 0.055],
            "trailing_activation_pct": [0.055, 0.07, 0.085],
            "trailing_giveback_pct": [0.025, 0.035, 0.05],
            "breakeven_activation_pct": [0.0, 0.035, 0.05],
            "breakeven_floor_pct": [0.0, 0.006, 0.012],
            "momentum_exit_min_return_pct": [0.04, 0.055, 0.07],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [10, 12, 16, 20],
            "pullback_lookback": [0, 6, 8],
            "pullback_ma_pct": [0.006, 0.012, 0.02],
            "momentum_lookback": [0, 4, 6, 8],
            "min_momentum_pct": [0.0, 0.006, 0.012],
            "max_momentum_pct": [0.08, 0.12, 0.18],
            "min_macd_hist_pct": [-0.004, -0.001, 0.0],
            "allow_soft_trend": [False],
            "retest_lookback": [0, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
        }
    if profile == "trend-hold":
        return {
            "target_pct": [0.05, 0.065, 0.08, 0.10],
            "intrabar_target_enabled": [False, True],
            "stop_loss_pct": [0.018, 0.024, 0.032, 0.04],
            "trailing_activation_pct": [0.035, 0.05, 0.065],
            "trailing_giveback_pct": [0.018, 0.026, 0.035],
            "breakeven_activation_pct": [0.0, 0.03, 0.045],
            "breakeven_floor_pct": [0.0, 0.008, 0.015],
            "momentum_exit_min_return_pct": [0.018, 0.03, 0.045],
            "exit_mode": ["managed", "target_stop_time"],
            "max_hold_bars": [16, 24, 32, 48],
            "pullback_lookback": [0, 6, 10, 14],
            "pullback_ma_pct": [0.006, 0.012, 0.024],
            "momentum_lookback": [0, 6, 10, 14],
            "min_momentum_pct": [0.0, 0.008, 0.016],
            "max_momentum_pct": [0.12, 0.18, 0.26],
            "min_macd_hist_pct": [-0.003, -0.001, 0.0],
            "allow_soft_trend": [False, True],
            "retest_lookback": [0, 3, 5, 8],
            "retest_tolerance_pct": [0.004, 0.008, 0.012, 0.018],
        }
    if profile == "success-rate":
        return {
            "target_pct": [0.018, 0.024, 0.032, 0.04, 0.05],
            "intrabar_target_enabled": [False],
            "stop_loss_pct": [0.01, 0.012, 0.016, 0.02, 0.024],
            "trailing_activation_pct": [0.018, 0.024, 0.032],
            "trailing_giveback_pct": [0.008, 0.012, 0.018],
            "breakeven_activation_pct": [0.0, 0.018, 0.024, 0.032],
            "breakeven_floor_pct": [0.0, 0.004, 0.008, 0.012],
            "momentum_exit_min_return_pct": [0.0, 0.012, 0.018],
            "exit_mode": ["managed"],
            "max_hold_bars": [4, 5, 6, 8, 10],
            "pullback_lookback": [0, 4, 6, 8],
            "pullback_ma_pct": [0.006, 0.012, 0.02],
            "momentum_lookback": [0, 4, 6, 8],
            "min_momentum_pct": [-0.004, 0.0, 0.006],
            "max_momentum_pct": [0.04, 0.07, 0.1, 0.14],
            "min_macd_hist_pct": [-0.004, -0.001, 0.0],
            "allow_soft_trend": [False, True],
            "retest_lookback": [0, 3, 5],
            "retest_tolerance_pct": [0.004, 0.008, 0.012],
        }
    return {
        "target_pct": [0.024, 0.032, 0.04, 0.05, 0.065],
        "intrabar_target_enabled": [False],
        "stop_loss_pct": [0.012, 0.016, 0.02, 0.024, 0.03],
        "trailing_activation_pct": [0.015],
        "trailing_giveback_pct": [0.012],
        "breakeven_activation_pct": [0.0],
        "breakeven_floor_pct": [0.0],
        "momentum_exit_min_return_pct": [-1.0],
        "exit_mode": ["managed"],
        "max_hold_bars": [4, 5, 6, 7, 8],
        "pullback_lookback": [0],
        "pullback_ma_pct": [0.0],
        "momentum_lookback": [0],
        "min_momentum_pct": [-1.0],
        "max_momentum_pct": [1.0],
        "min_macd_hist_pct": [-1.0],
        "allow_soft_trend": [False],
        "retest_lookback": [0],
        "retest_tolerance_pct": [0.0],
    }


def _setup_space(profile: str = "balanced") -> list[dict[str, float | int]]:
    rows = []
    if profile == "60m-pullback-profit-runner":
        consolidation_space = (1, 2, 3, 4)
        range_space = (0.08, 0.12, 0.18, 0.26)
    elif profile == "60m-pullback-risk-control":
        consolidation_space = (1, 2, 3, 4)
        range_space = (0.08, 0.12, 0.18, 0.26)
    elif profile == "60m-pullback-reclaim":
        consolidation_space = (1, 2, 3, 4)
        range_space = (0.08, 0.12, 0.18, 0.26)
    elif profile == "60m-secondary-start":
        consolidation_space = (1, 2, 3, 4, 5)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "60m-frequency-runner":
        consolidation_space = (1, 2, 3, 4, 5, 6)
        range_space = (0.10, 0.16, 0.22, 0.30, 0.40)
    elif profile == "60m-runner-exit":
        consolidation_space = (1, 2, 3, 4)
        range_space = (0.10, 0.16, 0.22, 0.30)
    elif profile == "60m-frequency":
        consolidation_space = (1, 2, 3, 4, 5, 6)
        range_space = (0.10, 0.16, 0.22, 0.30, 0.40)
    elif profile == "60m-relative-continuation":
        consolidation_space = (1, 2, 3, 4, 5)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "60m-sample-swing":
        consolidation_space = (1, 2, 3, 4, 5, 6)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "60m-confirmed-swing":
        consolidation_space = (3, 4, 5, 6, 8)
        range_space = (0.10, 0.14, 0.18, 0.24, 0.32)
    elif profile == "ignition-balanced":
        consolidation_space = (1, 2, 3, 4, 5)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "ignition-quality":
        consolidation_space = (1, 2, 3, 4)
        range_space = (0.08, 0.12, 0.18, 0.26)
    elif profile == "ignition-relaxed":
        consolidation_space = (1, 2, 3, 4, 5, 6)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34, 0.45)
    elif profile == "ignition-continuation":
        consolidation_space = (1, 2, 3, 4, 5)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "momentum-burst":
        consolidation_space = (1, 2, 3, 4)
        range_space = (0.08, 0.12, 0.18, 0.26)
    elif profile == "exit-tight":
        consolidation_space = (1, 2, 3, 4, 5)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "sample-high-return":
        consolidation_space = (1, 2, 3, 4, 5, 6)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34, 0.45)
    elif profile in {"breakout-chase", "stable-2pct"}:
        consolidation_space = (3, 4, 5, 6, 8)
        range_space = (0.08, 0.12, 0.18, 0.26)
    elif profile == "high-coverage-return":
        consolidation_space = (2, 3, 4, 5, 6, 8)
        range_space = (0.08, 0.12, 0.18, 0.26, 0.34)
    elif profile == "trend-hold":
        consolidation_space = (6, 8, 10, 12)
        range_space = (0.11, 0.16, 0.22, 0.28)
    else:
        consolidation_space = (4, 5, 6, 8)
        range_space = (0.09, 0.11, 0.13, 0.16)
    for consolidation_bars in consolidation_space:
        for max_range in range_space:
            for min_close in (0.52, 0.56, 0.60, 0.64):
                rows.append({
                    "consolidation_bars": consolidation_bars,
                    "max_consolidation_range_pct": max_range,
                    "min_close_position": min_close,
                    "max_upper_shadow_pct": 0.024 if min_close >= 0.60 else 0.034,
                    "max_chase_pct": 0.045 if max_range <= 0.11 else 0.065,
                    "min_reclaim_pct": -0.001 if consolidation_bars <= 5 else 0.0,
                    "slope_bars": 3 if min_close >= 0.60 else 2,
                    "min_ma13_slope": 0.001 if min_close >= 0.60 else 0.0,
                    "min_ma34_slope": 0.0 if max_range <= 0.11 else -0.002,
                })
    return rows


def _entry_shape_space(profile: str) -> dict[str, list[float | int]]:
    if profile == "60m-pullback-profit-runner":
        return {
            "breakout_lookback": [8, 10, 12, 16],
            "min_volume_ratio": [0.75, 0.85, 0.95, 1.05],
        }
    if profile == "60m-pullback-risk-control":
        return {
            "breakout_lookback": [8, 10, 12, 16],
            "min_volume_ratio": [0.75, 0.85, 0.95, 1.05],
        }
    if profile == "60m-pullback-reclaim":
        return {
            "breakout_lookback": [8, 10, 12, 16],
            "min_volume_ratio": [0.75, 0.85, 0.95, 1.05],
        }
    if profile == "60m-secondary-start":
        return {
            "breakout_lookback": [5, 6, 8, 10, 12, 16],
            "min_volume_ratio": [0.85, 0.95, 1.0, 1.08, 1.15],
        }
    if profile == "60m-frequency-runner":
        return {
            "breakout_lookback": [4, 5, 6, 8, 10, 12],
            "min_volume_ratio": [0.75, 0.85, 0.95, 1.0, 1.08],
        }
    if profile == "60m-runner-exit":
        return {
            "breakout_lookback": [5, 6, 8, 10, 12],
            "min_volume_ratio": [0.85, 0.95, 1.0, 1.08, 1.15],
        }
    if profile == "60m-frequency":
        return {
            "breakout_lookback": [4, 5, 6, 8, 10, 12],
            "min_volume_ratio": [0.75, 0.85, 0.95, 1.0, 1.08],
        }
    if profile == "60m-relative-continuation":
        return {
            "breakout_lookback": [6, 8, 10, 12, 16],
            "min_volume_ratio": [0.9, 1.0, 1.08, 1.15, 1.25],
        }
    if profile == "60m-sample-swing":
        return {
            "breakout_lookback": [6, 8, 10, 12, 14, 16],
            "min_volume_ratio": [0.95, 1.0, 1.08, 1.15, 1.25, 1.38],
        }
    if profile == "60m-confirmed-swing":
        return {
            "breakout_lookback": [8, 10, 12, 14, 16],
            "min_volume_ratio": [1.08, 1.15, 1.25, 1.38, 1.55],
        }
    if profile == "ignition-balanced":
        return {
            "breakout_lookback": [5, 6, 8, 10, 12, 16],
            "min_volume_ratio": [0.95, 1.0, 1.08, 1.15, 1.25],
        }
    if profile == "ignition-quality":
        return {
            "breakout_lookback": [5, 6, 8, 10, 12],
            "min_volume_ratio": [1.0, 1.08, 1.15, 1.25, 1.38],
        }
    if profile == "ignition-relaxed":
        return {
            "breakout_lookback": [5, 6, 8, 10, 12, 16],
            "min_volume_ratio": [0.85, 0.95, 1.0, 1.08, 1.15, 1.25],
        }
    if profile == "ignition-continuation":
        return {
            "breakout_lookback": [6, 8, 10, 12, 16],
            "min_volume_ratio": [1.0, 1.08, 1.15, 1.25, 1.38],
        }
    if profile == "momentum-burst":
        return {
            "breakout_lookback": [5, 6, 8, 10, 12],
            "min_volume_ratio": [1.15, 1.25, 1.38, 1.55, 1.8],
        }
    return {
        "breakout_lookback": [8, 10, 12, 14, 16, 20],
        "min_volume_ratio": [1.0, 1.08, 1.15, 1.25, 1.38, 1.55],
    }


def _entry_filter_space(mode: str = "any") -> list[dict[str, float | int]]:
    if mode == "catalyst":
        return [
            {"min_trend_strength": 0.0, "min_volume_ratio": 0.9, "max_chase_pct": 0.095, "relative_strength_lookback": 4, "min_relative_strength_pct": 0.004, "min_context_momentum_pct": -0.012, "context_ma_window": 13, "min_context_ma_bias_pct": -0.004},
            {"min_trend_strength": 0.004, "min_volume_ratio": 0.95, "max_chase_pct": 0.085, "relative_strength_lookback": 6, "min_relative_strength_pct": 0.008, "min_context_momentum_pct": -0.006, "context_ma_window": 13, "min_context_ma_bias_pct": -0.002},
            {"min_trend_strength": 0.008, "min_volume_ratio": 1.0, "max_chase_pct": 0.075, "relative_strength_lookback": 8, "min_relative_strength_pct": 0.012, "min_context_momentum_pct": 0.0, "context_ma_window": 20, "min_context_ma_bias_pct": 0.0},
            {"min_trend_strength": 0.012, "min_volume_ratio": 1.08, "max_chase_pct": 0.065, "relative_strength_lookback": 10, "min_relative_strength_pct": 0.016, "min_context_momentum_pct": 0.002, "context_ma_window": 20, "min_context_ma_bias_pct": 0.002},
        ]
    if mode == "mainwave_regime":
        return [
            {"min_trend_strength": 0.0, "min_volume_ratio": 0.75, "max_chase_pct": 0.11, "relative_strength_lookback": 4, "min_relative_strength_pct": 0.0, "min_context_momentum_pct": -0.012, "context_ma_window": 13, "min_context_ma_bias_pct": -0.004},
            {"min_trend_strength": 0.004, "min_volume_ratio": 0.85, "max_chase_pct": 0.095, "relative_strength_lookback": 6, "min_relative_strength_pct": 0.002, "min_context_momentum_pct": -0.006, "context_ma_window": 13, "min_context_ma_bias_pct": -0.002},
            {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.085, "relative_strength_lookback": 8, "min_relative_strength_pct": 0.004, "min_context_momentum_pct": 0.0, "context_ma_window": 20, "min_context_ma_bias_pct": 0.0},
            {"min_trend_strength": 0.008, "min_volume_ratio": 0.95, "max_chase_pct": 0.075, "relative_strength_lookback": 10, "min_relative_strength_pct": 0.006, "min_context_momentum_pct": 0.002, "context_ma_window": 20, "min_context_ma_bias_pct": 0.002},
        ]
    if mode == "mainwave":
        return [
            {"min_trend_strength": 0.0, "min_volume_ratio": 0.75, "max_chase_pct": 0.11},
            {"min_trend_strength": 0.004, "min_volume_ratio": 0.85, "max_chase_pct": 0.095, "relative_strength_lookback": 4, "min_relative_strength_pct": -0.004, "min_context_momentum_pct": -0.025},
            {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.085, "relative_strength_lookback": 6, "min_relative_strength_pct": 0.0, "min_context_momentum_pct": -0.018},
            {"min_trend_strength": 0.008, "min_volume_ratio": 0.95, "max_chase_pct": 0.075, "relative_strength_lookback": 8, "min_relative_strength_pct": 0.002, "min_context_momentum_pct": -0.012},
        ]
    if mode == "quality":
        return [
            {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.07, "min_quality_score": 18},
            {"min_trend_strength": 0.008, "min_volume_ratio": 0.95, "max_chase_pct": 0.065, "min_quality_score": 22, "relative_strength_lookback": 4, "min_relative_strength_pct": 0.002, "min_context_momentum_pct": -0.018},
            {"min_trend_strength": 0.010, "min_volume_ratio": 1.0, "max_chase_pct": 0.06, "min_quality_score": 26, "relative_strength_lookback": 6, "min_relative_strength_pct": 0.004, "min_context_momentum_pct": -0.012},
            {"min_trend_strength": 0.014, "min_volume_ratio": 1.08, "max_chase_pct": 0.055, "min_quality_score": 30, "relative_strength_lookback": 8, "min_relative_strength_pct": 0.006, "min_context_momentum_pct": -0.006},
        ]
    if mode == "loose":
        return [
            {},
            {"min_trend_strength": 0.0, "min_volume_ratio": 0.75, "max_chase_pct": 0.09},
            {"min_trend_strength": 0.004, "min_volume_ratio": 0.85, "max_chase_pct": 0.08, "relative_strength_lookback": 4, "min_relative_strength_pct": 0.0, "min_context_momentum_pct": -0.02},
            {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.07, "relative_strength_lookback": 6, "min_relative_strength_pct": 0.004, "min_context_momentum_pct": -0.012},
        ]
    base = [
        {},
        {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.05},
        {"min_trend_strength": 0.012, "min_volume_ratio": 1.0, "max_chase_pct": 0.045},
        {"min_trend_strength": 0.018, "min_volume_ratio": 1.08, "max_chase_pct": 0.038},
        {"min_trend_strength": 0.025, "min_volume_ratio": 1.15, "max_chase_pct": 0.07, "min_quality_score": 25},
    ]
    relative = [
        {"min_trend_strength": 0.006, "min_volume_ratio": 0.9, "max_chase_pct": 0.06, "relative_strength_lookback": 6, "min_relative_strength_pct": 0.006, "min_context_momentum_pct": -0.012},
        {"min_trend_strength": 0.012, "min_volume_ratio": 1.0, "max_chase_pct": 0.055, "relative_strength_lookback": 8, "min_relative_strength_pct": 0.012, "min_context_momentum_pct": -0.008},
        {"min_trend_strength": 0.018, "min_volume_ratio": 1.08, "max_chase_pct": 0.05, "relative_strength_lookback": 10, "min_relative_strength_pct": 0.018, "min_context_momentum_pct": 0.0},
    ]
    market = [
        {
            "min_trend_strength": 0.006,
            "min_volume_ratio": 0.9,
            "max_chase_pct": 0.06,
            "relative_strength_lookback": 6,
            "min_relative_strength_pct": 0.004,
            "min_context_momentum_pct": -0.004,
            "context_ma_window": 13,
            "min_context_ma_bias_pct": -0.003,
        },
        {
            "min_trend_strength": 0.012,
            "min_volume_ratio": 1.0,
            "max_chase_pct": 0.055,
            "relative_strength_lookback": 8,
            "min_relative_strength_pct": 0.008,
            "min_context_momentum_pct": 0.0,
            "context_ma_window": 13,
            "min_context_ma_bias_pct": 0.0,
        },
        {
            "min_trend_strength": 0.018,
            "min_volume_ratio": 1.08,
            "max_chase_pct": 0.05,
            "relative_strength_lookback": 10,
            "min_relative_strength_pct": 0.012,
            "min_context_momentum_pct": 0.004,
            "context_ma_window": 20,
            "min_context_ma_bias_pct": 0.002,
        },
    ]
    if mode == "market":
        return market
    return relative if mode == "relative" else [*base, *relative]


def _summary(
    result: dict[str, object],
    params: dict[str, Any],
    *,
    target_return: float = 0.08,
    target_win_rate: float = 0.55,
    min_closed_trades: float = 5.0,
    max_holding_days: float | None = None,
) -> dict[str, object]:
    cases = [case for case in result.get("cases", []) if isinstance(case, dict)]
    active_cases = [case for case in cases if float(case.get("closed_trades") or 0) > 0]
    closed_trades = _average(cases, "closed_trades")
    active_closed_trades = _average(active_cases, "closed_trades")
    all_case_average_return = _average(cases, "average_return")
    average_return = _average(active_cases, "average_return")
    profit_factor = _average(active_cases, "profit_factor")
    win_rate = _average(active_cases, "win_rate")
    max_drawdown = _average(active_cases, "max_drawdown")
    average_holding_days = _average(active_cases, "average_holding_days")
    qualified_cases = sum(1 for case in cases if bool(case.get("qualified")))
    coverage = len(active_cases) / len(cases) if cases else 0.0
    objective_score = _objective_score(
        average_return=average_return,
        profit_factor=profit_factor,
        win_rate=win_rate,
        max_drawdown=max_drawdown,
        average_holding_days=average_holding_days,
        closed_trades=closed_trades,
        coverage=coverage,
        qualified_cases=qualified_cases,
        target_return=target_return,
        target_win_rate=target_win_rate,
        min_closed_trades=min_closed_trades,
        max_holding_days=max_holding_days,
    )
    return {
        "candidate_id": result["candidate_id"],
        "description": result["description"],
        "strategy": result["strategy"],
        "playbook": result["playbook"],
        "period": str(cases[0].get("period", "")) if cases else "",
        "objective_score": objective_score,
        "average_score": result["average_score"],
        "closed_trades": closed_trades,
        "active_closed_trades": active_closed_trades,
        "active_case_count": len(active_cases),
        "case_coverage": round(coverage, 4),
        "win_rate": win_rate,
        "average_return": average_return,
        "all_case_average_return": all_case_average_return,
        "profit_factor": profit_factor,
        "max_drawdown": max_drawdown,
        "average_holding_days": average_holding_days,
        "qualified_cases": qualified_cases,
        "case_count": len(cases),
        "params": params,
    }


def _objective_score(
    *,
    average_return: float,
    profit_factor: float,
    win_rate: float,
    max_drawdown: float,
    average_holding_days: float,
    closed_trades: float,
    coverage: float = 1.0,
    qualified_cases: int,
    target_return: float = 0.08,
    target_win_rate: float = 0.55,
    min_closed_trades: float = 5.0,
    max_holding_days: float | None = None,
) -> float:
    sample_shortfall = max(min_closed_trades - closed_trades, 0.0)
    sample_penalty = sample_shortfall * 42.0
    coverage_penalty = max(0.50 - coverage, 0.0) * 220.0
    qualified_penalty = max(min_closed_trades - qualified_cases, 0.0) * 1.0
    holding_limit = max_holding_days if max_holding_days is not None else 6.0
    holding_penalty = max(average_holding_days - holding_limit, 0.0) * 2.0
    negative_penalty = 20.0 if average_return <= 0 else 0.0
    target_gap_penalty = max(target_return - average_return, 0.0) * 180.0
    win_rate_gap_penalty = max(target_win_rate - win_rate, 0.0) * 18.0
    sample_ratio = min(closed_trades / min_closed_trades, 1.0) if min_closed_trades > 0 else 1.0
    coverage_ratio = min(coverage / 0.50, 1.0)
    effective_return = average_return * sample_ratio * coverage_ratio
    capped_profit_factor = min(profit_factor, 5.0)
    return round(
        effective_return * 1400.0
        + capped_profit_factor * 1.8
        + win_rate * 10.0
        + qualified_cases * 0.25
        - max_drawdown * 70.0
        - sample_penalty
        - coverage_penalty
        - qualified_penalty
        - holding_penalty
        - negative_penalty
        - target_gap_penalty
        - win_rate_gap_penalty,
        4,
    )


def _target_met(
    row: dict[str, object],
    target_return: float,
    min_closed_trades: float,
    target_win_rate: float = 0.0,
    max_holding_days: float | None = None,
) -> bool:
    holding_ok = max_holding_days is None or float(row.get("average_holding_days") or 0) <= max_holding_days
    return (
        float(row.get("average_return") or 0) >= target_return
        and float(row.get("closed_trades") or 0) >= min_closed_trades
        and float(row.get("win_rate") or 0) >= target_win_rate
        and float(row.get("case_coverage", 1.0) or 0) >= 0.25
        and holding_ok
    )


def _candidate_file_payload(row: dict[str, object], candidate_id: str) -> dict[str, object]:
    return {
        "id": candidate_id,
        "description": f"{row['period']}收益率局部搜索达标候选，来源 {row['candidate_id']}",
        "strategy": str(row["strategy"]),
        "playbook": "intraday_quick",
        "periods": [str(row["period"])],
        "symbols": [],
        "params": row["params"],
    }


def _average(rows: list[dict[str, object]], key: str) -> float:
    return round(sum(float(row.get(key) or 0) for row in rows) / max(len(rows), 1), 4)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _return_from_values(values: list[float], lookback: int) -> float:
    if len(values) <= lookback or values[-lookback - 1] <= 0:
        return 0.0
    return values[-1] / values[-lookback - 1] - 1


def _float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
