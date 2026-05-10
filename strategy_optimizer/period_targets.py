from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PeriodTarget:
    target_return: float
    target_win_rate: float
    min_closed_trades: float
    max_holding_days: float


PERIOD_TARGETS: dict[str, PeriodTarget] = {
    "30m": PeriodTarget(target_return=0.05, target_win_rate=0.55, min_closed_trades=4.0, max_holding_days=5.0),
    "60m": PeriodTarget(target_return=0.065, target_win_rate=0.58, min_closed_trades=2.0, max_holding_days=6.0),
    "day": PeriodTarget(target_return=0.08, target_win_rate=0.60, min_closed_trades=3.0, max_holding_days=10.0),
}


def period_target(period: str) -> PeriodTarget:
    return PERIOD_TARGETS.get(period, PERIOD_TARGETS["30m"])
