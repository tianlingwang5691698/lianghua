from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

from app.api.data import symbol_name

from strategy_optimizer.rank_elite_pool import _symbol_group
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR
from strategy_optimizer.search_strategy_candidates import DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.search_strategy_candidates import _symbols_with_periods


def main() -> None:
    parser = argparse.ArgumentParser(description="Rank research-only multi-timeframe early main-wave candidates.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = rank_multi_timeframe_early_pool(args.market_cache_dir, top=args.top)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_multi_timeframe_early_main_wave_pool",
        "rule": "week/day direction + 15m/5m stabilization + 60m confirmation",
        "rows": rows,
    }
    output_path = args.output or args.artifacts_dir / "multi_timeframe_early_pool.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "count": len(rows),
        "top_symbol": rows[0]["symbol"] if rows else None,
        "top_score": rows[0]["score"] if rows else None,
    }, ensure_ascii=False))


def rank_multi_timeframe_early_pool(market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR, *, top: int = 12) -> list[dict[str, object]]:
    symbols = sorted(set(
        _symbols_with_periods(market_cache_dir, ["day"])
        + _symbols_with_periods(market_cache_dir, ["15m"])
        + _symbols_with_periods(market_cache_dir, ["5m"])
    ))
    symbols = [symbol for symbol in symbols if not _is_market_index(symbol)]
    rows = [
        row for symbol in symbols
        if (row := score_multi_timeframe_symbol(market_cache_dir, symbol)) is not None
    ]
    rows.sort(
        key=lambda row: (
            float(row["score"]),
            float(row["small_timeframe_score"]),
            float(row["day_score"]),
        ),
        reverse=True,
    )
    return [{"rank": rank, **row} for rank, row in enumerate(rows[: max(top, 0)], start=1)]


def _is_market_index(symbol: str) -> bool:
    return symbol.upper() in {"000001.SH", "399001.SZ", "399006.SZ", "000300.SH", "000905.SH", "000852.SH"}


def score_multi_timeframe_symbol(market_cache_dir: Path, symbol: str) -> dict[str, object] | None:
    day_rows = _load_rows(market_cache_dir, symbol, "day")
    small_pick = _best_small_timeframe(market_cache_dir, symbol)
    sixty_rows = _load_rows(market_cache_dir, symbol, "60m")
    week_rows = _load_rows(market_cache_dir, symbol, "week")
    if len(day_rows) < 60 or small_pick is None:
        return None

    day = _direction_score(day_rows, long_window=60, short_window=20)
    week = _direction_score(week_rows, long_window=20, short_window=5) if len(week_rows) >= 20 else {"score": 50.0, "ok": True, "momentum": 0.0}
    small_period, small = small_pick
    sixty = _sixty_confirmation_score(sixty_rows) if len(sixty_rows) >= 34 else {"score": 50.0, "ok": True, "momentum": 0.0}
    if not bool(day["ok"]) or not bool(small["ok"]):
        return None

    group = _symbol_group(symbol)
    score = (
        float(week["score"]) * 0.18
        + float(day["score"]) * 0.30
        + float(small["score"]) * 0.34
        + float(sixty["score"]) * 0.14
        + (4 if group["is_leader"] else 0)
    )
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "sector": group["name"],
        "sector_code": group["code"],
        "is_leader": group["is_leader"],
        "score": round(score, 4),
        "small_period": small_period,
        "week_score": round(float(week["score"]), 4),
        "day_score": round(float(day["score"]), 4),
        "small_timeframe_score": round(float(small["score"]), 4),
        "sixty_score": round(float(sixty["score"]), 4),
        "day_momentum": day["momentum"],
        "small_momentum": small["momentum"],
        "small_reclaim": small["reclaim"],
        "small_macd_recover": small["macd_recover"],
        "sixty_momentum": sixty["momentum"],
        "reasons": _reasons(day, small, sixty, group),
        "decision": "多周期主升预警候选",
    }


def _best_small_timeframe(market_cache_dir: Path, symbol: str) -> tuple[str, dict[str, object]] | None:
    candidates: list[tuple[str, dict[str, object]]] = []
    for period in ["5m", "15m"]:
        rows = _load_rows(market_cache_dir, symbol, period)
        if len(rows) >= 34:
            candidates.append((period, _small_stabilization_score(rows)))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (bool(item[1]["ok"]), float(item[1]["score"])), reverse=True)
    return candidates[0]


def _direction_score(rows: list[dict[str, object]], *, long_window: int, short_window: int) -> dict[str, object]:
    closes = [_float(row.get("close")) for row in rows]
    close = closes[-1]
    short_ma = _mean(closes[-short_window:])
    long_ma = _mean(closes[-long_window:])
    momentum = _return(closes, min(short_window, len(closes) - 1))
    ok = close > long_ma and short_ma >= long_ma * 0.97 and momentum >= -0.04
    score = 50 + max(momentum, -0.08) * 180 + (12 if close > short_ma else 0) + (10 if short_ma > long_ma else 0)
    return {"score": _bounded(score), "ok": ok, "momentum": round(momentum, 4)}


def _small_stabilization_score(rows: list[dict[str, object]]) -> dict[str, object]:
    closes = [_float(row.get("close")) for row in rows]
    volumes = [_float(row.get("volume")) for row in rows]
    close = closes[-1]
    ma7 = _mean(closes[-7:])
    ma13 = _mean(closes[-13:])
    ma34 = _mean(closes[-34:])
    momentum_6 = _return(closes, 6)
    momentum_13 = _return(closes, 13)
    hist = _macd_hist(closes)
    volume_ratio = volumes[-1] / _mean(volumes[-20:]) if _mean(volumes[-20:]) > 0 else 0.0
    reclaim = close > ma7 > ma13 and ma13 >= ma34 * 0.985
    macd_recover = hist[-1] > hist[-2] > min(hist[-5:-1]) and hist[-1] > -close * 0.006
    compression = _range_pct(closes[-20:])
    ok = reclaim and macd_recover and momentum_6 > 0 and compression <= 0.18
    score = (
        45
        + max(momentum_6, -0.04) * 260
        + max(momentum_13, -0.08) * 110
        + (16 if reclaim else -8)
        + (14 if macd_recover else -8)
        + max(0.0, 1 - compression / 0.22) * 10
        + min(volume_ratio, 3.0) * 3
    )
    return {
        "score": _bounded(score),
        "ok": ok,
        "momentum": round(momentum_6, 4),
        "reclaim": reclaim,
        "macd_recover": macd_recover,
    }


def _sixty_confirmation_score(rows: list[dict[str, object]]) -> dict[str, object]:
    closes = [_float(row.get("close")) for row in rows]
    close = closes[-1]
    ma13 = _mean(closes[-13:])
    ma34 = _mean(closes[-34:])
    momentum = _return(closes, 12)
    ok = close > ma13 and ma13 >= ma34 * 0.985 and momentum >= -0.02
    score = 50 + max(momentum, -0.08) * 160 + (12 if close > ma13 else 0) + (8 if ma13 >= ma34 else 0)
    return {"score": _bounded(score), "ok": ok, "momentum": round(momentum, 4)}


def _reasons(day: dict[str, object], small: dict[str, object], sixty: dict[str, object], group: dict[str, object]) -> list[str]:
    reasons = []
    if float(day["momentum"]) > 0:
        reasons.append("日线方向向上")
    if small["reclaim"]:
        reasons.append("小级别均线收复")
    if small["macd_recover"]:
        reasons.append("小级别MACD修复")
    if float(sixty["momentum"]) >= 0:
        reasons.append("60分钟未走弱")
    if group["is_leader"]:
        reasons.append("板块核心")
    return reasons or ["观察"]


def _load_rows(market_cache_dir: Path, symbol: str, period: str) -> list[dict[str, object]]:
    path = market_cache_dir / f"{symbol.replace('.', '_')}_{period}.json"
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [row for row in payload if isinstance(row, dict)] if isinstance(payload, list) else []


def _return(values: list[float], lookback: int) -> float:
    if len(values) <= lookback or values[-lookback - 1] <= 0:
        return 0.0
    return values[-1] / values[-lookback - 1] - 1


def _range_pct(values: list[float]) -> float:
    low = min(values) if values else 0.0
    high = max(values) if values else 0.0
    return high / low - 1 if low > 0 else 1.0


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


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _bounded(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 4)


def _float(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


if __name__ == "__main__":
    main()
