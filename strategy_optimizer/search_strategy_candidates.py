from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

from app.api.data import MARKET_MONITOR_GROUPS, bars as market_bars, symbol_name

from packages.research import ResearchInput, score_stock_research, summarize_research_events
from packages.research.event_store import load_all_research_events
from strategy_optimizer.strategy_validator import StrategyCandidate, is_qualified, validate_candidate


OPTIMIZER_ROOT = Path(__file__).resolve().parent
DEFAULT_CANDIDATES_DIR = OPTIMIZER_ROOT / "candidates"
DEFAULT_ARTIFACTS_DIR = OPTIMIZER_ROOT / "artifacts"
DEFAULT_MARKET_CACHE_DIR = Path("data/cache/market")
DEFAULT_RESEARCH_EVENTS_PATH = Path("data/research/events.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank research-only strategy candidates.")
    parser.add_argument("--candidates-dir", type=Path, default=DEFAULT_CANDIDATES_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--research-events-path", type=Path, default=DEFAULT_RESEARCH_EVENTS_PATH)
    parser.add_argument("--no-research-score", action="store_true")
    parser.add_argument("--limit", type=int, default=20000)
    parser.add_argument("--random-symbols", type=int, default=12)
    parser.add_argument("--seed", type=int, default=20260504)
    args = parser.parse_args()

    candidates = [_load_candidate(path) for path in sorted(args.candidates_dir.glob("*.json"))]
    rng = random.Random(args.seed)
    candidates = [
        _with_random_symbols(candidate, args.market_cache_dir, args.random_symbols, rng)
        for candidate in candidates
    ]

    def load_bars(symbol: str, period: str) -> list[dict[str, Any]]:
        return market_bars(symbol=symbol, period=period, limit=args.limit)

    research_provider = None if args.no_research_score else _make_research_provider(args.research_events_path)
    leaderboard = [validate_candidate(candidate, load_bars, research_provider) for candidate in candidates]
    leaderboard.sort(key=lambda row: float(row["average_score"]), reverse=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only",
        "seed": args.seed,
        "random_symbols": args.random_symbols,
        "ranking_rule": "technical_playbook_score + research_bonus(sector/news/notice/value/risk)",
        "best_by_period": _best_by_period(leaderboard),
        "return_leader_by_period": _return_leader_by_period(leaderboard),
        "leaderboard": leaderboard,
    }
    output_path = args.artifacts_dir / "leaderboard.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "leaderboard_file": str(output_path), "candidates": len(leaderboard)}, ensure_ascii=False))


def _load_candidate(path: Path) -> StrategyCandidate:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return StrategyCandidate(
        id=str(payload.get("id") or path.stem),
        description=str(payload.get("description") or path.stem),
        strategy=str(payload["strategy"]),
        playbook=str(payload.get("playbook") or payload["strategy"]),
        periods=[str(item) for item in payload.get("periods", [])],
        symbols=[str(item).upper() for item in payload.get("symbols", [])],
        params=dict(payload.get("params", {})),
    )


def _with_random_symbols(
    candidate: StrategyCandidate,
    market_cache_dir: Path,
    random_symbols: int,
    rng: random.Random,
) -> StrategyCandidate:
    if random_symbols <= 0:
        return candidate
    pool = _symbols_with_periods(market_cache_dir, candidate.periods)
    if not pool:
        return candidate
    sample_size = min(random_symbols, len(pool))
    symbols = sorted(rng.sample(pool, sample_size))
    return StrategyCandidate(
        id=candidate.id,
        description=f"{candidate.description} / random_sample={sample_size}",
        strategy=candidate.strategy,
        playbook=candidate.playbook,
        periods=candidate.periods,
        symbols=symbols,
        params=candidate.params,
    )


def _symbols_with_periods(market_cache_dir: Path, periods: list[str]) -> list[str]:
    period_sets = [_cached_symbols_for_period(market_cache_dir, period) for period in periods]
    if not period_sets:
        return []
    common = set.intersection(*period_sets)
    return sorted(symbol for symbol in common if not symbol.startswith(("000001.SH", "399001.SZ", "399006.SZ")))


def _cached_symbols_for_period(market_cache_dir: Path, period: str) -> set[str]:
    symbols: set[str] = set()
    suffix = f"_{period}.json"
    for path in market_cache_dir.glob(f"*{suffix}"):
        symbol = _symbol_from_cache_name(path.name, suffix)
        if symbol:
            symbols.add(symbol)
    return symbols


def _symbol_from_cache_name(name: str, suffix: str) -> str:
    stem = name.removesuffix(suffix)
    parts = stem.rsplit("_", 1)
    if len(parts) != 2:
        return ""
    code, market = parts
    return f"{code}.{market}".upper()


def _best_by_period(leaderboard: list[dict[str, object]]) -> dict[str, object]:
    output: dict[str, object] = {}
    for period in ("15m", "30m", "60m", "day"):
        rows = [_period_candidate_summary(candidate, period) for candidate in leaderboard]
        rows = [row for row in rows if row is not None]
        rows.sort(key=lambda row: float(row["average_score"]), reverse=True)
        best = rows[0] if rows else None
        output[period] = {
            "period": period,
            "best": best,
            "qualified": bool(best and int(best["qualified_cases"]) > 0 and float(best["average_return"]) > 0),
            "top": rows[:10],
        }
    return output


def _return_leader_by_period(leaderboard: list[dict[str, object]]) -> dict[str, object]:
    output: dict[str, object] = {}
    for period in ("15m", "30m", "60m", "day"):
        rows = [_period_candidate_summary(candidate, period) for candidate in leaderboard]
        rows = [
            row for row in rows
            if row is not None
            and float(row["average_return"]) > 0
            and float(row["closed_trades"]) >= 5
        ]
        rows.sort(key=lambda row: (float(row["average_return"]), float(row["closed_trades"]), int(row["qualified_cases"])), reverse=True)
        output[period] = {
            "period": period,
            "best": rows[0] if rows else None,
            "top": rows[:10],
        }
    return output


def _period_candidate_summary(candidate: dict[str, object], period: str) -> dict[str, object] | None:
    cases = [row for row in candidate.get("cases", []) if isinstance(row, dict) and str(row.get("period")) == period]
    if not cases:
        return None
    return {
        "candidate_id": candidate["candidate_id"],
        "description": candidate["description"],
        "strategy": candidate["strategy"],
        "playbook": candidate["playbook"],
        "period": period,
        "average_score": _average(cases, "score"),
        "technical_score": _average(cases, "technical_score"),
        "research_score": _average(cases, "research_score"),
        "closed_trades": _average(cases, "closed_trades"),
        "win_rate": _average(cases, "win_rate"),
        "average_return": _average(cases, "average_return"),
        "profit_factor": _average(cases, "profit_factor"),
        "max_drawdown": _average(cases, "max_drawdown"),
        "average_holding_days": _average(cases, "average_holding_days"),
        "qualified_cases": sum(1 for row in cases if bool(row.get("qualified"))),
        "case_count": len(cases),
    }


def _average(rows: list[dict[str, object]], key: str) -> float:
    return round(sum(float(row.get(key) or 0) for row in rows) / max(len(rows), 1), 4)


def _make_research_provider(path: Path):
    events_by_symbol: dict[str, list[object]] = {}
    for event in load_all_research_events(path):
        events_by_symbol.setdefault(event.symbol, []).append(event)

    def provider(
        candidate: StrategyCandidate,
        symbol: str,
        period: str,
        metrics: dict[str, object],
    ) -> dict[str, object]:
        sector = _symbol_sector(symbol)
        research_events = summarize_research_events(events_by_symbol.get(symbol, []))
        score = score_stock_research(ResearchInput(
            symbol=symbol,
            name=symbol_name(symbol),
            sector_code=str(sector["code"]),
            sector_name=str(sector["name"]),
            is_leader=bool(sector["leader"]),
            strategy=f"{candidate.strategy}:{candidate.playbook}:{period}",
            closed_trades=int(metrics.get("closed_trades") or 0),
            win_rate=float(metrics.get("win_rate") or 0),
            average_return=float(metrics.get("average_return") or 0),
            profit_factor=float(metrics.get("profit_factor") or 0),
            max_drawdown=float(metrics.get("max_drawdown") or 0),
            candidate=is_qualified(metrics, period, candidate.playbook),
            news_sentiment=research_events["news_sentiment"],
            notice_sentiment=research_events["notice_sentiment"],
            news_count=int(research_events["news_count"]),
            notice_count=int(research_events["notice_count"]),
            research_source=str(research_events["source"]),
        ))
        return {
            "research_score": float(score["final_score"]),
            "rating": str(score["rating"]),
            "components": score["components"],
        }

    return provider


def _symbol_sector(symbol: str) -> dict[str, object]:
    for group in MARKET_MONITOR_GROUPS:
        if group["mode"] != "sector":
            continue
        symbols = [str(row) for row in group["symbols"]]
        if symbol in symbols:
            return {
                "code": str(group["code"]),
                "name": str(group["name"]),
                "leader": symbol in group["leaders"],
            }
    return {"code": "", "name": "", "leader": False}


if __name__ == "__main__":
    main()
