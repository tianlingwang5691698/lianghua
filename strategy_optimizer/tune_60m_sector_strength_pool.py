from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from app.api.data import symbol_name

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.rank_60m_pool import _load_period_rows
from strategy_optimizer.rank_elite_pool import _symbol_group
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader, _target_for_period


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate 60m strategy on a broader sector-strength research pool.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_entry_confirmation_protective_exit_tuning.json")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_sector_strength_pool_validation.json")
    args = parser.parse_args()

    artifact = json.loads(args.source.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(artifact)
    pool = rank_sector_strength_pool(args.market_cache_dir, themes=args.themes, top=args.top)
    symbols = [str(row["symbol"]) for row in pool]
    candidate = StrategyCandidate(
        id=f"{base.id}_sector_strength_pool",
        description=f"{base.description} sector-strength pool",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=symbols,
        params=base.params,
    )
    target = _target_for_period(period)
    result = validate_candidate(candidate, _local_cache_loader(args.market_cache_dir, args.limit), None)
    summary = _summary(
        result,
        candidate.params,
        target_return=target.target_return,
        target_win_rate=target.target_win_rate,
        min_closed_trades=target.min_closed_trades,
        max_holding_days=target.max_holding_days,
    )
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_sector_strength_pool_validation",
        "source": str(args.source),
        "period": period,
        "pool": pool,
        "symbols": symbols,
        "summary": {
            **{key: value for key, value in summary.items() if key != "params"},
            "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
        },
        "cases": result["cases"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "symbols": symbols,
        "average_return": payload["summary"]["average_return"],
        "win_rate": payload["summary"]["win_rate"],
        "closed_trades": payload["summary"]["closed_trades"],
        "target_met": payload["summary"]["target_met"],
    }, ensure_ascii=False))


def rank_sector_strength_pool(
    market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR,
    *,
    themes: list[str] | None = None,
    top: int = 12,
) -> list[dict[str, object]]:
    scored = [row for symbol in research_symbols(themes) if (row := score_sector_strength_symbol(market_cache_dir, symbol)) is not None]
    sector_context = _sector_context(scored)
    rows = []
    for row in scored:
        context = sector_context.get(str(row["sector_code"]), {})
        merged = {**row, **context}
        if int(merged.get("sector_sync_count") or 0) >= 2 and float(merged.get("sector_momentum_12") or 0) >= -0.003:
            rows.append(merged)
    rows.sort(key=lambda row: (float(row["score"]), float(row.get("sector_momentum_12") or 0), float(row["momentum_12"])), reverse=True)
    return [{"rank": rank, **row} for rank, row in enumerate(rows[: max(top, 0)], start=1)]


def score_sector_strength_symbol(market_cache_dir: Path, symbol: str) -> dict[str, object] | None:
    day_rows = _load_period_rows(market_cache_dir, symbol, "day")
    rows = _load_period_rows(market_cache_dir, symbol, "60m")
    if len(day_rows) < 34 or len(rows) < 34:
        return None
    group = _symbol_group(symbol)
    if not group["code"]:
        return None
    day_closes = [_float(row.get("close")) for row in day_rows]
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    momentum_6 = _return(closes, 6)
    momentum_12 = _return(closes, 12)
    momentum_24 = _return(closes, 24)
    day_momentum_5 = _return(day_closes, 5)
    day_momentum_20 = _return(day_closes, 20)
    ma13 = _mean(closes[-13:])
    ma34 = _mean(closes[-34:])
    close = closes[-1]
    volume_ratio = volumes[-1] / _mean(volumes[-20:]) if _mean(volumes[-20:]) > 0 else 0.0
    intraday_ok = close > ma13 * 0.985 and ma13 >= ma34 * 0.975 and momentum_24 >= -0.06
    day_ok = day_momentum_20 >= -0.08 and day_momentum_5 >= -0.04
    if not intraday_ok or not day_ok:
        return None
    score = (
        55
        + max(day_momentum_20, -0.12) * 150
        + max(day_momentum_5, -0.08) * 120
        + max(momentum_12, -0.08) * 180
        + max(momentum_6, -0.06) * 100
        + min(volume_ratio, 3.0) * 4
        + (7 if group["is_leader"] else 0)
    )
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "sector": group["name"],
        "sector_code": group["code"],
        "is_leader": group["is_leader"],
        "score": round(score, 4),
        "day_momentum_5": round(day_momentum_5, 4),
        "day_momentum_20": round(day_momentum_20, 4),
        "momentum_6": round(momentum_6, 4),
        "momentum_12": round(momentum_12, 4),
        "momentum_24": round(momentum_24, 4),
        "volume_ratio_60m": round(volume_ratio, 4),
        "reasons": _reasons(day_momentum_20, momentum_12, volume_ratio, bool(group["is_leader"])),
        "decision": "进入60分钟板块强度研究池",
    }


def _sector_context(rows: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        grouped.setdefault(str(row["sector_code"]), []).append(row)
    output: dict[str, dict[str, object]] = {}
    for code, members in grouped.items():
        synced = [row for row in members if float(row.get("momentum_12") or 0) > 0]
        output[code] = {
            "sector_sync_count": len(synced),
            "sector_momentum_12": round(_mean([float(row.get("momentum_12") or 0) for row in members]), 4),
            "sector_score": round(_mean([float(row.get("score") or 0) for row in members]), 4),
        }
    return output


def _reasons(day_momentum_20: float, momentum_12: float, volume_ratio: float, is_leader: bool) -> list[str]:
    reasons = []
    if day_momentum_20 > 0:
        reasons.append("日线趋势未弱")
    if momentum_12 > 0:
        reasons.append("60分钟转强")
    if volume_ratio >= 1.2:
        reasons.append("60分钟量能放大")
    if is_leader:
        reasons.append("板块核心")
    return reasons or ["板块同步观察"]


def _return(values: list[float], lookback: int) -> float:
    if len(values) <= lookback or values[-lookback - 1] <= 0:
        return 0.0
    return values[-1] / values[-lookback - 1] - 1


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
