from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from app.core.database import SessionLocal, engine
from app.models import Base, DailyPlanItemRecord


@dataclass(frozen=True)
class SamplePlan:
    symbol: str
    name: str
    action: str
    strategy: str
    reason: str
    returns: tuple[float, ...]


SAMPLES = [
    SamplePlan("300750.SZ", "宁德时代", "短线观察", "short_swing_1_2d", "量能回补，15/30分钟观察", (0.018, -0.009, 0.026, 0.011)),
    SamplePlan("002230.SZ", "科大讯飞", "短线观察", "short_swing_1_2d", "AI主题强度回升，等待回踩", (-0.012, 0.021, 0.016, -0.006)),
    SamplePlan("600760.SH", "中航沈飞", "主升浪观察", "main_wave_trend", "军工趋势延续，日线突破跟踪", (0.036, 0.024, -0.014, 0.041)),
    SamplePlan("601127.SH", "赛力斯", "主升浪观察", "main_wave_trend", "新能源车主线强，观察放量突破", (0.052, -0.018, 0.033, 0.027)),
]


def main() -> None:
    Base.metadata.create_all(bind=engine)
    start = date.today() - timedelta(days=14)
    session = SessionLocal()
    try:
        inserted = 0
        updated = 0
        for day_offset in range(8):
            plan_date = (start + timedelta(days=day_offset)).isoformat()
            for index, sample in enumerate(SAMPLES):
                return_rate = sample.returns[day_offset % len(sample.returns)]
                row = (
                    session.query(DailyPlanItemRecord)
                    .filter(
                        DailyPlanItemRecord.plan_date == plan_date,
                        DailyPlanItemRecord.symbol == sample.symbol,
                        DailyPlanItemRecord.action == sample.action,
                        DailyPlanItemRecord.strategy == sample.strategy,
                    )
                    .one_or_none()
                )
                if row is None:
                    row = DailyPlanItemRecord(
                        plan_date=plan_date,
                        symbol=sample.symbol,
                        action=sample.action,
                        strategy=sample.strategy,
                    )
                    session.add(row)
                    inserted += 1
                else:
                    updated += 1
                row.name = sample.name
                row.reason = sample.reason
                row.source = "sample_seed"
                row.status = "rejected" if index == 1 and day_offset % 5 == 0 else "confirmed"
                row.execution_status = "not_executed" if row.status == "rejected" else "executed"
                row.outcome_status = "skipped" if row.status == "rejected" else ("hit" if return_rate > 0 else "miss")
                row.outcome_return = None if row.status == "rejected" else return_rate
                row.note = "local sample only"
                row.outcome_note = "seeded review sample; no order execution"
        session.commit()
        print(f"seeded daily plan history: inserted={inserted} updated={updated}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
