from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from strategy_optimizer.diagnose_60m_return_distribution import candidate_from_optimizer_artifact
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import StrategyCandidate
from strategy_optimizer.validate_60m_fit_runner_oos import _cache_loader, _validate_scenario
from strategy_optimizer.validate_multi_timeframe_early_pool import _target_for_period


DEFAULT_FIT_ARTIFACT = DEFAULT_ARTIFACTS_DIR / "60m_runner_symbol_fit_classification.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Filter 60m runner symbols by per-symbol OOS robustness.")
    parser.add_argument("--source", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_fit_runner_exit_tuning.json")
    parser.add_argument("--fit-artifact", type=Path, default=DEFAULT_FIT_ARTIFACT)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--min-robust-symbols", type=int, default=3)
    parser.add_argument("--output", type=Path, default=DEFAULT_ARTIFACTS_DIR / "60m_runner_robust_symbols.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    fit_artifact = json.loads(args.fit_artifact.read_text(encoding="utf-8"))
    base, period = candidate_from_optimizer_artifact(source)
    target = _target_for_period(period)
    candidates = candidate_symbols(fit_artifact)
    rows = [
        _validate_symbol(base, period, symbol, args.market_cache_dir, args.limit, target)
        for symbol in candidates
    ]
    robust_symbols = [str(row["symbol"]) for row in rows if robust_symbol_passes(row)]
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_runner_robust_symbol_filter",
        "source": str(args.source),
        "fit_artifact": str(args.fit_artifact),
        "period": period,
        "candidates": candidates,
        "robust_symbols": robust_symbols,
        "rows": rows,
        "min_robust_symbols": args.min_robust_symbols,
        "promotion_ready": promotion_ready(robust_symbols, args.min_robust_symbols),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(args.output),
        "candidate_count": len(candidates),
        "robust_symbols": robust_symbols,
        "promotion_ready": payload["promotion_ready"],
        "rows": [_compact_row(row) for row in rows],
    }, ensure_ascii=False))


def candidate_symbols(fit_artifact: dict[str, Any]) -> list[str]:
    rows = [row for row in fit_artifact.get("rows", []) if isinstance(row, dict)]
    symbols: list[str] = []
    for row in rows:
        if str(row.get("fit")) not in {"fit", "watch"}:
            continue
        symbol = str(row.get("symbol") or "")
        if symbol and symbol not in symbols:
            symbols.append(symbol)
    return symbols


def _validate_symbol(
    base: StrategyCandidate,
    period: str,
    symbol: str,
    market_cache_dir: Path,
    limit: int,
    target: object,
) -> dict[str, object]:
    full = _validate_scenario(base, period, "full", [symbol], _cache_loader(market_cache_dir, limit, None), target)
    oos = _validate_scenario(base, period, "last_30pct_oos", [symbol], _cache_loader(market_cache_dir, limit, (0.7, 1.0)), target)
    return {
        "symbol": symbol,
        "full": full,
        "last_30pct_oos": oos,
        "robust": robust_symbol_passes({"full": full, "last_30pct_oos": oos}),
    }


def robust_symbol_passes(row: dict[str, object]) -> bool:
    full = row.get("full")
    oos = row.get("last_30pct_oos")
    if not isinstance(full, dict) or not isinstance(oos, dict):
        return False
    return (
        float(full.get("average_return") or 0) >= 0.065
        and float(full.get("closed_trades") or 0) >= 2.0
        and float(full.get("average_holding_days") or 0) <= 6.0
        and float(oos.get("average_return") or 0) >= 0.02
        and float(oos.get("closed_trades") or 0) >= 1.0
        and float(oos.get("win_rate") or 0) >= 0.55
        and float(oos.get("average_holding_days") or 0) <= 6.0
    )


def promotion_ready(robust_symbols: list[str], min_robust_symbols: int = 3) -> bool:
    return len(robust_symbols) >= min_robust_symbols


def _compact_row(row: dict[str, object]) -> dict[str, object]:
    full = row["full"]
    oos = row["last_30pct_oos"]
    assert isinstance(full, dict)
    assert isinstance(oos, dict)
    return {
        "symbol": row["symbol"],
        "robust": row["robust"],
        "full_return": full["average_return"],
        "full_trades": full["closed_trades"],
        "oos_return": oos["average_return"],
        "oos_win_rate": oos["win_rate"],
        "oos_trades": oos["closed_trades"],
        "oos_holding_days": oos["average_holding_days"],
    }


if __name__ == "__main__":
    main()
