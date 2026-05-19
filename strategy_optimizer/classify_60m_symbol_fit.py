from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.optimize_60m_return import _summary, _target_met
from strategy_optimizer.rank_multi_timeframe_early_pool import _is_market_index
from strategy_optimizer.research_universe import research_symbols
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate, validate_candidate
from strategy_optimizer.validate_multi_timeframe_early_pool import _local_cache_loader, _target_for_period


DEFAULT_SOURCE = DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json"
DEFAULT_OUTPUT = DEFAULT_ARTIFACTS_DIR / "60m_runner_symbol_fit_classification.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Classify per-symbol fit for the current 60m runner strategy.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--themes", nargs="*", default=["ai", "robotics", "defense", "ev"])
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    artifact = json.loads(args.source.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(artifact)
    target = _target_for_period(period)
    rows = [
        _classify_symbol(base, symbol, args.market_cache_dir, args.limit)
        for symbol in research_symbols(args.themes)
        if not _is_market_index(symbol)
    ]
    rows = [row for row in rows if row is not None]
    rows.sort(key=lambda row: (float(row["fit_score"]), float(row["average_return"]), float(row["closed_trades"])), reverse=True)
    fit_symbols = [str(row["symbol"]) for row in rows if row["fit"] == "fit"]
    watch_symbols = [str(row["symbol"]) for row in rows if row["fit"] in {"fit", "watch"}]
    fit_summary = _validate_pool(base, fit_symbols, args.market_cache_dir, args.limit, target) if fit_symbols else None
    watch_summary = _validate_pool(base, watch_symbols, args.market_cache_dir, args.limit, target) if watch_symbols else None
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_runner_symbol_fit_classifier",
        "source": str(args.source),
        "period": period,
        "fit_symbols": fit_symbols,
        "watch_symbols": watch_symbols,
        "fit_summary": fit_summary,
        "watch_summary": watch_summary,
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "fit_symbols": fit_symbols,
        "fit_count": len(fit_symbols),
        "fit_average_return": fit_summary["average_return"] if fit_summary else None,
        "fit_win_rate": fit_summary["win_rate"] if fit_summary else None,
        "fit_closed_trades": fit_summary["closed_trades"] if fit_summary else None,
        "watch_count": len(watch_symbols),
        "watch_average_return": watch_summary["average_return"] if watch_summary else None,
        "watch_win_rate": watch_summary["win_rate"] if watch_summary else None,
        "watch_closed_trades": watch_summary["closed_trades"] if watch_summary else None,
        "target_met": bool((fit_summary and fit_summary["target_met"]) or (watch_summary and watch_summary["target_met"])),
    }, ensure_ascii=False))


def _classify_symbol(base: StrategyCandidate, symbol: str, market_cache_dir: Path, limit: int) -> dict[str, object] | None:
    candidate = StrategyCandidate(
        id=f"{base.id}_{symbol.replace('.', '_')}",
        description=f"{base.description} per-symbol fit {symbol}",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=[symbol],
        params=base.params,
    )
    result = validate_candidate(candidate, _local_cache_loader(market_cache_dir, limit), None)
    cases = [case for case in result.get("cases", []) if isinstance(case, dict)]
    if not cases:
        return None
    case = cases[0]
    trades = float(case.get("closed_trades") or 0)
    avg_return = float(case.get("average_return") or 0)
    win_rate = float(case.get("win_rate") or 0)
    max_drawdown = float(case.get("max_drawdown") or 0)
    holding_days = float(case.get("average_holding_days") or 0)
    fit = fit_label(trades=trades, average_return=avg_return, win_rate=win_rate, max_drawdown=max_drawdown)
    score = avg_return * 120 + win_rate * 18 + min(trades, 6) * 2 - max_drawdown * 80 - max(holding_days - 6, 0) * 2
    return {
        "symbol": symbol,
        "fit": fit,
        "fit_score": round(score, 4),
        "average_return": round(avg_return, 4),
        "win_rate": round(win_rate, 4),
        "closed_trades": round(trades, 4),
        "max_drawdown": round(max_drawdown, 4),
        "average_holding_days": round(holding_days, 4),
        "profit_factor": case.get("profit_factor"),
    }


def fit_label(*, trades: float, average_return: float, win_rate: float, max_drawdown: float) -> str:
    if trades <= 0:
        return "no_signal"
    if trades >= 2 and average_return >= 0.03 and win_rate >= 0.55 and max_drawdown <= 0.04:
        return "fit"
    if trades >= 1 and average_return > 0 and win_rate >= 0.45:
        return "watch"
    return "reject"


def _validate_pool(base: StrategyCandidate, symbols: list[str], market_cache_dir: Path, limit: int, target: object) -> dict[str, object]:
    candidate = StrategyCandidate(
        id=f"{base.id}_fit_pool",
        description=f"{base.description} fit-symbol pool",
        strategy=base.strategy,
        playbook=base.playbook,
        periods=base.periods,
        symbols=symbols,
        params=base.params,
    )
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
        "target_met": _target_met(summary, target.target_return, target.min_closed_trades, target.target_win_rate, target.max_holding_days),
    }


if __name__ == "__main__":
    main()
