from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CANDIDATES_DIR = Path(__file__).resolve().parent / "candidates"


def main() -> None:
    CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)
    for path in CANDIDATES_DIR.glob("auto_*.json"):
        path.unlink()
    candidates = [*_intraday_candidates(), *_day_candidates(), _rebound_candidate()]
    for candidate in candidates:
        path = CANDIDATES_DIR / f"{candidate['id']}.json"
        path.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "generated": len(candidates), "dir": str(CANDIDATES_DIR)}, ensure_ascii=False))


def _intraday_candidates() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for period, max_hold, target_set in _intraday_period_profiles():
        for breakout in (8, 12, 16):
            for volume in (1.1, 1.25, 1.45):
                for target, stop in target_set:
                    for setup_name, setup_params in _short_quick_setup_profiles(period):
                        for structure_name, entry_filters in _intraday_structures():
                            suffix = f"q1_{period}_b{breakout}_v{str(volume).replace('.', '')}_t{str(target).replace('.', '')}_s{str(stop).replace('.', '')}_{setup_name}_{structure_name}"
                            params: dict[str, Any] = {
                                "breakout_lookback": breakout,
                                "min_volume_ratio": volume,
                                "target_pct": target,
                                "stop_loss_pct": stop,
                                "max_hold_bars": max_hold,
                                "entry_filters": entry_filters,
                                **setup_params,
                            }
                            rows.append({
                                "id": f"auto_intraday_{suffix}",
                                "description": f"自动候选 超短 short_quick_v1 {period} breakout{breakout} vol{volume} target{target} stop{stop} {setup_name} {structure_name}",
                                "strategy": "short_quick_v1",
                                "playbook": "intraday_quick",
                                "periods": [period],
                                "symbols": [],
                                "params": params,
                            })
    return rows


def _short_quick_setup_profiles(period: str) -> list[tuple[str, dict[str, float | int]]]:
    base = {
        "consolidation_bars": 8,
        "max_consolidation_range_pct": 0.075,
        "min_close_position": 0.62,
        "max_upper_shadow_pct": 0.018,
        "max_chase_pct": 0.035,
        "min_reclaim_pct": 0.002,
    }
    if period != "60m":
        return [("strict", base)]
    return [
        ("strict", base),
        ("balanced", {
            "consolidation_bars": 6,
            "max_consolidation_range_pct": 0.105,
            "min_close_position": 0.58,
            "max_upper_shadow_pct": 0.026,
            "max_chase_pct": 0.05,
            "min_reclaim_pct": 0.0,
            "slope_bars": 3,
            "min_ma13_slope": 0.001,
            "min_ma34_slope": -0.001,
        }),
        ("sample", {
            "consolidation_bars": 5,
            "max_consolidation_range_pct": 0.13,
            "min_close_position": 0.55,
            "max_upper_shadow_pct": 0.032,
            "max_chase_pct": 0.065,
            "min_reclaim_pct": -0.001,
            "slope_bars": 2,
            "min_ma13_slope": 0.0,
            "min_ma34_slope": -0.002,
        }),
        ("rising", {
            "consolidation_bars": 5,
            "max_consolidation_range_pct": 0.11,
            "min_close_position": 0.58,
            "max_upper_shadow_pct": 0.026,
            "max_chase_pct": 0.055,
            "min_reclaim_pct": 0.0,
            "slope_bars": 4,
            "min_ma13_slope": 0.002,
            "min_ma34_slope": 0.0,
        }),
    ]


def _day_candidates() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for strategy in ("main_wave_trend_v2", "main_wave_trend_v3"):
        for volume in (1.0, 1.1, 1.2):
            for support in (0.012, 0.018, 0.024):
                for structure_name, entry_filters in _day_structures():
                    params: dict[str, Any] = {
                        "support_tolerance": support,
                        "reclaim_volume_multiplier": volume,
                        "stop_loss_pct": 0.045 if strategy == "main_wave_trend_v3" else 0.06,
                        "entry_filters": entry_filters,
                    }
                    if strategy == "main_wave_trend_v3":
                        params["min_quality_score"] = 76
                    rows.append({
                        "id": f"auto_day_{strategy[-2:]}_v{str(volume).replace('.', '')}_s{str(support).replace('.', '')}_{structure_name}",
                        "description": f"自动候选 日K主升 {strategy} vol{volume} support{support} {structure_name}",
                        "strategy": strategy,
                        "playbook": "main_wave_swing",
                        "periods": ["day"],
                        "symbols": [],
                        "params": params,
                    })
    return rows


def _rebound_candidate() -> dict[str, Any]:
    return {
        "id": "auto_rebound_baseline",
        "description": "反弹策略基准线，用于和主升候选对照",
        "strategy": "ma_reversion_w_macd",
        "playbook": "rebound",
        "periods": ["30m", "60m", "day"],
        "symbols": [],
        "params": {},
    }


def _intraday_structures() -> list[tuple[str, dict[str, float]]]:
    return [
        ("base", {}),
        ("trendvol", {"min_trend_strength": 0.01, "min_volume_ratio": 0.9, "max_chase_pct": 0.045}),
        ("tight", {"min_trend_strength": 0.015, "min_volume_ratio": 1.05, "max_chase_pct": 0.035}),
    ]


def _intraday_period_profiles() -> list[tuple[str, int, tuple[tuple[float, float], ...]]]:
    return [
        ("15m", 10, ((0.014, 0.010), (0.018, 0.012), (0.024, 0.016))),
        ("30m", 8, ((0.018, 0.012), (0.025, 0.018), (0.032, 0.020))),
        ("60m", 6, ((0.024, 0.016), (0.032, 0.020), (0.040, 0.024))),
    ]


def _day_structures() -> list[tuple[str, dict[str, float]]]:
    return [
        ("base", {}),
        ("trendvol", {"min_trend_strength": 0.04, "min_volume_ratio": 1.0, "max_chase_pct": 0.06}),
        ("tight", {"min_trend_strength": 0.06, "min_volume_ratio": 1.15, "max_chase_pct": 0.045}),
    ]


if __name__ == "__main__":
    main()
