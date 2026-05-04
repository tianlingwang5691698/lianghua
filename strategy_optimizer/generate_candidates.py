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
    for strategy in ("main_wave_trend_v2", "main_wave_trend_v3"):
        for fast, slow in ((21, 34), (34, 55), (55, 89)):
            for volume in (0.75, 0.9, 1.05):
                for support in (0.025, 0.035):
                    for structure_name, entry_filters in _intraday_structures():
                        suffix = f"{strategy[-2:]}_{fast}_{slow}_v{str(volume).replace('.', '')}_s{str(support).replace('.', '')}_{structure_name}"
                        params: dict[str, Any] = {
                            "long_ma_fast_window": fast,
                            "long_ma_slow_window": slow,
                            "min_setup_bars": max(slow + 10, 45),
                            "breakout_lookback": fast,
                            "support_tolerance": support,
                            "reclaim_volume_multiplier": volume,
                            "intraday_mode": True,
                            "entry_filters": entry_filters,
                        }
                        if strategy == "main_wave_trend_v3":
                            params["min_quality_score"] = 70
                        rows.append({
                            "id": f"auto_intraday_{suffix}",
                            "description": f"自动候选 分钟超短 {strategy} MA{fast}/{slow} vol{volume} support{support} {structure_name}",
                            "strategy": strategy,
                            "playbook": "intraday_quick",
                            "periods": ["30m", "60m"],
                            "symbols": [],
                            "params": params,
                        })
    return rows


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


def _day_structures() -> list[tuple[str, dict[str, float]]]:
    return [
        ("base", {}),
        ("trendvol", {"min_trend_strength": 0.04, "min_volume_ratio": 1.0, "max_chase_pct": 0.06}),
        ("tight", {"min_trend_strength": 0.06, "min_volume_ratio": 1.15, "max_chase_pct": 0.045}),
    ]


if __name__ == "__main__":
    main()
