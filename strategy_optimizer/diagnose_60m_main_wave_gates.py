from __future__ import annotations

import argparse
import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path

from packages.strategies.main_wave_start_60m import _Row
from packages.strategies.main_wave_start_60m import _breakout_setup_at
from packages.strategies.main_wave_start_60m import _confirmed_breakout_setup
from packages.strategies.main_wave_start_60m import _has_values
from packages.strategies.main_wave_start_60m import _macd_hist
from packages.strategies.main_wave_start_60m import _slope_ok
from packages.strategies.main_wave_start_60m import _sma
from packages.strategies.main_wave_start_60m import _to_row
from strategy_optimizer.rank_60m_main_wave_pool import rank_60m_main_wave_pool
from strategy_optimizer.rank_60m_pool import _load_period_rows
from strategy_optimizer.search_strategy_candidates import DEFAULT_ARTIFACTS_DIR, DEFAULT_MARKET_CACHE_DIR
from strategy_optimizer.strategy_validator import _entry_filter_passes


@dataclass(frozen=True)
class MainWaveGateParams:
    breakout_lookback: int = 10
    compression_lookback: int = 8
    max_compression_pct: float = 0.13
    min_breakout_pct: float = 0.008
    volume_window: int = 20
    min_volume_ratio: float = 1.05
    ma_alignment_tolerance_pct: float = 0.004
    min_ma13_slope: float = -0.001
    min_ma34_slope: float = -0.002
    min_macd_hist_pct: float = -0.01
    min_close_position: float = 0.52
    confirmation_lookback: int = 6
    retest_tolerance_pct: float = 0.016
    max_failed_retest_pct: float = 0.035
    confirmation_breakout_pct: float = 0.0
    min_retest_rebound_pct: float = 0.0
    semi_confirmation_enabled: bool = True
    min_hold_above_breakout_bars: int = 2


GATE_KEYS = [
    "eligible_bars",
    "raw_breakout",
    "confirmed_setup",
    "volume_ok",
    "trend_ok",
    "slope_ok",
    "macd_ok",
    "close_position_ok",
    "entry_ok",
    "entry_filter_ok",
]

DEFAULT_QUALITY_FILTERS = {
    "min_trend_strength": 0.008,
    "min_volume_ratio": 0.95,
    "max_chase_pct": 0.065,
    "min_quality_score": 22,
    "relative_strength_lookback": 4,
    "min_relative_strength_pct": 0.002,
    "min_context_momentum_pct": -0.018,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnose 60m main-wave entry gate attrition.")
    parser.add_argument("--market-cache-dir", type=Path, default=DEFAULT_MARKET_CACHE_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--top", type=int, default=24)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    symbols = [str(row["symbol"]) for row in rank_60m_main_wave_pool(args.market_cache_dir, top=args.top)]
    payload = diagnose_main_wave_gates(args.market_cache_dir, symbols=symbols)
    output_path = args.output or args.artifacts_dir / "60m_main_wave_gate_diagnostic.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bottleneck = payload["bottlenecks"][0] if payload["bottlenecks"] else None
    print(json.dumps({
        "status": "ok",
        "output": str(output_path),
        "symbols": payload["symbols"],
        "entry_ok": payload["totals"]["entry_ok"],
        "top_bottleneck": bottleneck,
    }, ensure_ascii=False))


def diagnose_main_wave_gates(
    market_cache_dir: Path = DEFAULT_MARKET_CACHE_DIR,
    *,
    symbols: list[str],
    params: MainWaveGateParams | None = None,
) -> dict[str, object]:
    gate_params = params or MainWaveGateParams()
    context_rows = _load_period_rows(market_cache_dir, "000001.SH", "60m")
    symbol_rows = [_diagnose_symbol(market_cache_dir, symbol, gate_params, context_rows=context_rows) for symbol in symbols]
    totals = {key: sum(int(row["gates"][key]) for row in symbol_rows) for key in GATE_KEYS}
    transitions = _transition_rates(totals)
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "research_only_60m_main_wave_gate_diagnostic",
        "symbols": symbols,
        "params": gate_params.__dict__,
        "totals": totals,
        "transition_rates": transitions,
        "bottlenecks": _bottlenecks(transitions),
        "rows": symbol_rows,
    }


def _diagnose_symbol(
    market_cache_dir: Path,
    symbol: str,
    params: MainWaveGateParams,
    *,
    context_rows: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    rows = _load_period_rows(market_cache_dir, symbol, "60m")
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    gates = {key: 0 for key in GATE_KEYS}
    if not bars:
        return {"symbol": symbol, "bars": 0, "gates": gates, "first_entry_time": None}

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    volume_ma = _sma(volumes, params.volume_window)
    hist = _macd_hist(closes)
    min_bars = max(55, params.breakout_lookback + params.compression_lookback + params.volume_window + 5)
    first_entry_time = None

    for index in range(min_bars - 1, len(bars)):
        if not _has_values((index, index - 1, index - 3), ma7, ma13, ma34, volume_ma):
            continue
        gates["eligible_bars"] += 1
        if _raw_breakout_context(
            bars,
            index,
            breakout_lookback=params.breakout_lookback,
            compression_lookback=params.compression_lookback,
            max_compression_pct=params.max_compression_pct,
            min_breakout_pct=params.min_breakout_pct,
            confirmation_lookback=params.confirmation_lookback,
        ) is None:
            continue
        gates["raw_breakout"] += 1
        if _confirmed_breakout_setup(
            bars,
            index,
            breakout_lookback=params.breakout_lookback,
            compression_lookback=params.compression_lookback,
            max_compression_pct=params.max_compression_pct,
            min_breakout_pct=params.min_breakout_pct,
            confirmation_lookback=params.confirmation_lookback,
            retest_tolerance_pct=params.retest_tolerance_pct,
            max_failed_retest_pct=params.max_failed_retest_pct,
            confirmation_breakout_pct=params.confirmation_breakout_pct,
            min_retest_rebound_pct=params.min_retest_rebound_pct,
            semi_confirmation_enabled=params.semi_confirmation_enabled,
            min_hold_above_breakout_bars=params.min_hold_above_breakout_bars,
        ) is None:
            continue
        gates["confirmed_setup"] += 1
        if not _volume_ok(bars[index], volume_ma[index], params.min_volume_ratio):
            continue
        gates["volume_ok"] += 1
        if not _trend_ok(bars[index], ma7[index], ma13[index], ma34[index], params.ma_alignment_tolerance_pct):
            continue
        gates["trend_ok"] += 1
        if not (_slope_ok(ma13, index, 3, params.min_ma13_slope) and _slope_ok(ma34, index, 5, params.min_ma34_slope)):
            continue
        gates["slope_ok"] += 1
        if not _macd_ok(bars[index], hist, index, params.min_macd_hist_pct):
            continue
        gates["macd_ok"] += 1
        if not _close_position_ok(bars[index], params.min_close_position):
            continue
        gates["close_position_ok"] += 1
        gates["entry_ok"] += 1
        if not _entry_filter_passes(index, rows[index], rows, DEFAULT_QUALITY_FILTERS, context_rows):
            continue
        gates["entry_filter_ok"] += 1
        first_entry_time = first_entry_time or bars[index].time
    return {"symbol": symbol, "bars": len(bars), "gates": gates, "first_entry_time": first_entry_time}


def _volume_ok(bar: _Row, volume_ma: float | None, min_volume_ratio: float) -> bool:
    return bool(volume_ma and bar.volume / volume_ma >= min_volume_ratio)


def _raw_breakout_context(
    bars: list[_Row],
    index: int,
    *,
    breakout_lookback: int,
    compression_lookback: int,
    max_compression_pct: float,
    min_breakout_pct: float,
    confirmation_lookback: int,
) -> dict[str, float] | None:
    if confirmation_lookback <= 0:
        return _breakout_setup_at(
            bars,
            index,
            breakout_lookback=breakout_lookback,
            compression_lookback=compression_lookback,
            max_compression_pct=max_compression_pct,
            min_breakout_pct=min_breakout_pct,
        )
    start = max(0, index - confirmation_lookback)
    for breakout_index in range(index - 1, start - 1, -1):
        setup = _breakout_setup_at(
            bars,
            breakout_index,
            breakout_lookback=breakout_lookback,
            compression_lookback=compression_lookback,
            max_compression_pct=max_compression_pct,
            min_breakout_pct=min_breakout_pct,
        )
        if setup is not None:
            return setup
    return None


def _trend_ok(bar: _Row, ma7: float | None, ma13: float | None, ma34: float | None, tolerance: float) -> bool:
    return bool(ma7 and ma13 and ma34 and bar.close > ma7 and ma7 >= ma13 * (1 - tolerance) and ma13 >= ma34 * (1 - tolerance))


def _macd_ok(bar: _Row, hist: list[float], index: int, min_macd_hist_pct: float) -> bool:
    return hist[index] / bar.close >= min_macd_hist_pct and hist[index] > hist[index - 1] and hist[index] > min(hist[index - 3:index])


def _close_position_ok(bar: _Row, min_close_position: float) -> bool:
    close_position = (bar.close - bar.low) / (bar.high - bar.low) if bar.high > bar.low else 0.0
    return close_position >= min_close_position


def _transition_rates(totals: dict[str, int]) -> list[dict[str, object]]:
    rows = []
    for previous, current in zip(GATE_KEYS, GATE_KEYS[1:]):
        previous_count = totals[previous]
        current_count = totals[current]
        pass_rate = current_count / previous_count if previous_count else 0.0
        rows.append({
            "from": previous,
            "to": current,
            "from_count": previous_count,
            "to_count": current_count,
            "pass_rate": round(pass_rate, 4),
            "drop_count": previous_count - current_count,
        })
    return rows


def _bottlenecks(transitions: list[dict[str, object]]) -> list[dict[str, object]]:
    return sorted(transitions, key=lambda row: (float(row["pass_rate"]), -int(row["drop_count"])))


if __name__ == "__main__":
    main()
