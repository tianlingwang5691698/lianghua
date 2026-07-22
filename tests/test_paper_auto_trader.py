from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import AuditLogRecord, Base, FillRecord, OrderRecord, PositionRecord
from app.services.paper_auto_trader import (
    build_auto_trade_alerts,
    _bot_result_payload,
    _continuation_5m_alerts,
    _continuation_5m_prealerts,
    _eligible_alerts,
    _event_stock_label,
    _five_minute_entry_setup,
    _target_order_quantity,
    _weekly_pullback_15m_alerts,
    _weekly_pullback_15m_prealerts,
    _weekly_pullback_setup,
    execute_auto_alerts,
)
from packages.research.notification import BotSendResult


def test_trade_alert_feed_excludes_board_and_unrelated_upward_crosses(monkeypatch) -> None:
    buy = {"id": "buy", "entity_type": "stock", "direction": "breakout"}
    stock_sell = {"id": "sell", "entity_type": "stock", "direction": "breakdown"}
    board_sell = {"id": "board", "entity_type": "board", "direction": "breakdown"}
    unrelated_buy = {"id": "raw-buy", "entity_type": "stock", "direction": "breakout"}
    monkeypatch.setattr("app.services.paper_auto_trader._weekly_pullback_15m_alerts", lambda *_args: [buy])
    monkeypatch.setattr("app.services.paper_auto_trader._continuation_5m_alerts", lambda *_args: [])
    monkeypatch.setattr("app.services.paper_auto_trader._weekly_pullback_watchlist", lambda *_args: [])

    fifteen_member = {
        "symbol": "600001.SH",
        "ma_state": "below_both",
        "completed_ma_state": "below_both",
        "completed_latest_at": "2026-07-20 10:00",
        "completed_short_ma": 9.95,
        "completed_long_ma": 10.05,
    }
    result = build_auto_trade_alerts(
        {
            "5m": {
                "alerts": [stock_sell, board_sell, unrelated_buy],
                "boards": {
                    "GLBANK": {
                        "name": "银行",
                        "quote_time": "2026-07-20 10:07:00",
                        "members": [
                            {
                                "symbol": "600001.SH",
                                "name": "测试银行",
                                "latest": 9.7,
                                "ma_state": "below_both",
                                "completed_ma_state": "below_both",
                                "completed_latest_at": "2026-07-20 10:05",
                                "completed_latest_close": 9.8,
                                "completed_short_ma": 9.9,
                                "completed_long_ma": 10.0,
                            }
                        ],
                    }
                },
            },
            "15m": {"boards": {"GLBANK": {"members": [fifteen_member]}}},
        }
    )

    assert [row["direction"] for row in result["alerts"]] == ["breakdown", "breakout"]
    assert result["alerts"][0]["exit_strategy"] == "completed_dual_ma_state_5m_15m"
    assert result["alerts"][0]["price"] == 9.7
    assert result["alerts"][0]["evaluation_date"] == "2026-07-20"


def test_continuation_prealert_requires_strategy_context_and_leader_score() -> None:
    near = alert("600001.SH", "breakout", "2026-07-20 10:05", period="5m")
    near.update({"alert_type": "near", "distance_pct": -0.5, "ma_window": 77})
    five = {
        "boards": {
            "GLBANK": {
                "name": "银行",
                "alerts": [near],
                "members": [{"symbol": "600001.SH", "name": "龙头银行", "change_pct": 2.0}],
            }
        }
    }
    leader = {
        "symbol": "600001.SH",
        "completed_ma_state": "above_both",
        "leader_lead_bars": 16,
        "leader_excess_return_pct": 3.0,
        "leader_breakout_volume_ratio": 4.0,
    }
    fifteen = {"boards": {"GLBANK": {"members": [leader]}}}
    thirty = {"boards": {"GLBANK": {"members": [{"symbol": "600001.SH", "completed_ma_state": "above_both"}]}}}

    rows = _continuation_5m_prealerts(five, fifteen, thirty)

    assert len(rows) == 1
    assert rows[0]["alert_type"] == "near"
    assert rows[0]["entry_strategy"] == "higher_timeframe_continuation_5m"
    assert rows[0]["strategy_stage"] == "near"
    assert float(rows[0]["leader_score"]) >= 45


def test_weekly_prealert_keeps_near_signal_non_executable(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.paper_auto_trader._weekly_pullback_setup",
        lambda *_args, **_kwargs: {"ok": True, "ma_window": 77, "distance_pct": 0.8},
    )
    monkeypatch.setattr(
        "app.services.paper_auto_trader._board_15m_approach",
        lambda *_args, **_kwargs: {"ma_window": 77, "distance_pct": -0.6, "threshold_pct": 1.5},
    )
    near = alert("600001.SH", "breakout", "2026-07-20 10:05", period="15m")
    near.update({"alert_type": "near", "distance_pct": -0.4, "name": "龙头银行"})

    rows = _weekly_pullback_15m_prealerts(
        {"boards": {"GLBANK": {"name": "银行"}}},
        {"boards": {"GLBANK": {"alerts": [near], "board": {}, "board_near_threshold_pct": 1.5}}},
    )

    assert len(rows) == 1
    assert rows[0]["entry_strategy"] == "weekly_pullback_15m_start"
    assert rows[0]["alert_type"] == "near"
    assert rows[0]["strategy_stage"] == "near"


SHANGHAI = ZoneInfo("Asia/Shanghai")


def make_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return Session(engine)


def alert(
    symbol: str,
    direction: str,
    signal_time: str,
    *,
    board: str = "GLBANK",
    context_ok: bool = True,
    board_trend: str | None = None,
    board_near_ma: bool = True,
    board_distance_pct: float | None = None,
    period: str | None = None,
) -> dict[str, object]:
    resolved_trend = board_trend or ("up" if direction == "breakout" else "down")
    resolved_distance = board_distance_pct if board_distance_pct is not None else (-0.5 if direction == "breakout" else 0.5)
    resolved_period = period or "5m"
    row: dict[str, object] = {
        "id": f"{board}|{symbol}|{direction}|{signal_time}",
        "alert_type": "cross",
        "entity_type": "stock",
        "board_code": board,
        "board_name": "银行",
        "symbol": symbol,
        "name": symbol,
        "period": resolved_period,
        "ma_window": 77,
        "ma_value": 9.95,
        "direction": direction,
        "trend_confirmed": True,
        "board_context_ok": context_ok,
        "board_trend": resolved_trend,
        "board_near_ma": board_near_ma,
        "board_distance_pct": resolved_distance,
        "breadth_pct": 70.0,
        "time": signal_time,
        "price": 10.0,
    }
    if direction == "breakdown":
        row.update(
            {
                "exit_strategy": "completed_dual_ma_state_5m_15m",
                "completed_bar": True,
                "completed_ma_state": "below_both",
                "completed_short_ma": 10.1,
                "completed_long_ma": 10.2,
                "live_ma_state": "below_both",
                "evaluation_date": signal_time[:10],
                "fifteen_minute_completed_bar": True,
                "fifteen_minute_completed_ma_state": "below_both",
                "fifteen_minute_live_ma_state": "below_both",
            }
        )
    return row


def test_eligible_alerts_reject_legacy_raw_5m_breakout_entries() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    rows = _eligible_alerts(
        [
            alert("600001.SH", "breakout", "2026-07-20 10:05"),
            alert("600002.SH", "breakout", "2026-07-20 10:05", context_ok=False),
            alert("600003.SH", "breakout", "2026-07-20 09:30"),
            alert("600004.SH", "breakout", "2026-07-20 10:05", board_trend="down"),
            alert("600005.SH", "breakout", "2026-07-20 10:05", board_near_ma=False, board_distance_pct=-4.0),
            alert("600006.SH", "breakout", "2026-07-20 10:05", board_near_ma=False, board_distance_pct=4.0),
        ],
        now,
        max_age_minutes=10,
    )

    assert rows == []


def test_eligible_alerts_require_completed_5m_close_below_both_averages() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    below_ma77_only = alert("600001.SH", "breakdown", "2026-07-20 10:05")
    below_ma77_only["completed_ma_state"] = "mixed"
    below_ma99_only = alert("600002.SH", "breakdown", "2026-07-20 10:05")
    below_ma99_only["completed_ma_state"] = "mixed"
    unfinished = alert("600003.SH", "breakdown", "2026-07-20 10:05")
    unfinished["completed_bar"] = False
    completed_below_both = alert("600004.SH", "breakdown", "2026-07-20 10:05")
    fifteen_not_below_both = alert("600005.SH", "breakdown", "2026-07-20 10:05")
    fifteen_not_below_both["fifteen_minute_completed_ma_state"] = "mixed"
    rows = _eligible_alerts(
        [
            below_ma77_only,
            below_ma99_only,
            unfinished,
            completed_below_both,
            fifteen_not_below_both,
        ],
        now,
        max_age_minutes=10,
    )

    assert [row["symbol"] for row in rows] == ["600004.SH"]


def test_eligible_alerts_carry_completed_dual_ma_exit_state_across_trade_dates() -> None:
    row = alert("688143.SH", "breakdown", "2026-07-20 15:00")
    row["evaluation_date"] = "2026-07-21"

    rows = _eligible_alerts(
        [row],
        datetime(2026, 7, 21, 10, 10, tzinfo=SHANGHAI),
        max_age_minutes=10,
    )

    assert rows == [row]


def test_eligible_alerts_replace_raw_5m_buys_with_confirmed_continuation_buys() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    continuation = alert("600005.SH", "breakout", "2026-07-20 10:05", period="5m")
    continuation.update(
        {
            "alert_type": "confirm",
            "entry_strategy": "higher_timeframe_continuation_5m",
            "higher_timeframe_periods": ["30m"],
            "continuation_context_ok": True,
            "five_minute_confirmed": True,
        }
    )
    rows = _eligible_alerts(
        [
            alert("600001.SH", "breakout", "2026-07-20 10:05", period="5m"),
            alert("600002.SH", "breakout", "2026-07-20 10:05", period="15m"),
            alert("600003.SH", "breakdown", "2026-07-20 10:05", period="5m"),
            alert("600004.SH", "breakdown", "2026-07-20 10:05", period="15m"),
            continuation,
        ],
        now,
        max_age_minutes=10,
    )

    assert [row["symbol"] for row in rows] == ["600003.SH", "600005.SH"]


def test_eligible_continuation_entries_prioritize_leader_score_within_board() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    rows = []
    for symbol, score in (("600001.SH", 45.0), ("600002.SH", 82.0)):
        row = alert(symbol, "breakout", "2026-07-20 10:05", period="5m")
        row.update(
            {
                "alert_type": "confirm",
                "entry_strategy": "higher_timeframe_continuation_5m",
                "continuation_context_ok": True,
                "five_minute_confirmed": True,
                "leader_score": score,
            }
        )
        rows.append(row)

    eligible = _eligible_alerts(rows, now, max_age_minutes=10)

    assert [row["symbol"] for row in eligible] == ["600002.SH", "600001.SH"]


def test_eligible_entries_reject_st_and_star_st_names() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    rows = []
    for symbol, name in (("600001.SH", "ST太重"), ("600002.SH", "*ST风险"), ("600003.SH", "正常股")):
        row = alert(symbol, "breakout", "2026-07-20 10:05", period="5m")
        row.update(
            {
                "name": name,
                "alert_type": "confirm",
                "entry_strategy": "higher_timeframe_continuation_5m",
                "continuation_context_ok": True,
                "five_minute_confirmed": True,
            }
        )
        rows.append(row)

    eligible = _eligible_alerts(rows, now, max_age_minutes=10)

    assert [row["symbol"] for row in eligible] == ["600003.SH"]


def test_continuation_5m_entry_requires_completed_15m_and_30m_and_scores_leader() -> None:
    completed_times = ["2026-07-20 09:55", "2026-07-20 10:00", "2026-07-20 10:05", "2026-07-20 10:10"]
    cross = {
        "window": 77,
        "last_breakout_at": "2026-07-20 10:00",
        "last_breakout_confirmed": True,
        "last_breakdown_at": "2026-07-18 10:00",
        "distance_pct": 0.8,
        "current_ma": 10.2,
    }
    five_board = {
        "code": "BOARD-A",
        "name": "强势板块",
        "board_near_threshold_pct": 2.0,
        "members": [
            {
                "symbol": "600001.SH",
                "name": "强势股",
                "latest": 10.5,
                "change_pct": 2.5,
                "completed_times": completed_times,
                "completed_ma_state": "above_both",
                "ma_crosses": {"77": cross},
            }
        ],
    }
    fifteen_board = {
        "members": [
            {
                "symbol": "600001.SH",
                "completed_ma_state": "above_both",
                "leader_breakout_at": "2026-07-10 10:00",
                "leader_lead_bars": 16,
                "leader_excess_return_pct": 1.5,
                "leader_breakout_volume_ratio": 2.0,
            }
        ],
    }
    aligned_board = {
        "members": [{"symbol": "600001.SH", "completed_ma_state": "above_both"}],
    }
    below_board = {"members": [{"symbol": "600001.SH", "completed_ma_state": "below_both"}]}

    rows = _continuation_5m_alerts(
        {"boards": {"BOARD-A": five_board}},
        {"boards": {"BOARD-A": fifteen_board}},
        {"boards": {"BOARD-A": aligned_board}},
        {"boards": {"BOARD-A": below_board}},
    )

    assert len(rows) == 1
    assert rows[0]["entry_strategy"] == "higher_timeframe_continuation_5m"
    assert rows[0]["higher_timeframe_periods"] == ["15m", "30m"]
    assert rows[0]["reference_periods"] == []
    assert rows[0]["five_minute_distance_pct"] == 0.8
    assert rows[0]["entry_variant"] == "ma_reclaim_5m"
    assert rows[0]["time"] == "2026-07-20 10:10"
    assert rows[0]["strength_rank"] == 1
    assert rows[0]["leader_score"] == 57.0
    assert rows[0]["leader_rank"] == 1

    assert _continuation_5m_alerts(
        {"boards": {"BOARD-A": five_board}},
        {"boards": {"BOARD-A": fifteen_board}},
        {"boards": {"BOARD-A": below_board}},
        {"boards": {"BOARD-A": below_board}},
    ) == []

    half_below_fifteen = {
        "members": [
            *fifteen_board["members"],
            {"symbol": "600002.SH", "completed_ma_state": "below_both"},
        ]
    }
    assert _continuation_5m_alerts(
        {"boards": {"BOARD-A": five_board}},
        {"boards": {"BOARD-A": half_below_fifteen}},
        {"boards": {"BOARD-A": aligned_board}},
        {"boards": {"BOARD-A": below_board}},
    ) == []


def test_morning_ma_reclaim_waits_for_two_following_five_minute_bars() -> None:
    member = {
        "completed_ma_state": "above_both",
        "completed_times": ["2026-07-22 09:35", "2026-07-22 09:40", "2026-07-22 09:45"],
        "ma_crosses": {
            "77": {
                "window": 77,
                "last_breakout_at": "2026-07-22 09:40",
                "last_breakout_confirmed": True,
                "last_breakdown_at": "",
                "distance_pct": 0.5,
                "current_ma": 10.0,
            }
        },
    }

    assert _five_minute_entry_setup(member, threshold=1.5) is None

    member["completed_times"].append("2026-07-22 09:50")
    setup = _five_minute_entry_setup(member, threshold=1.5)

    assert setup is not None
    assert setup["confirmed_at"] == "2026-07-22 09:50"
    assert setup["confirmation_bars"] == 2


def test_tail_ma_reclaim_uses_cross_bar_but_stops_at_1450() -> None:
    member = {
        "completed_ma_state": "above_both",
        "completed_times": ["2026-07-22 14:25", "2026-07-22 14:30"],
        "ma_crosses": {
            "77": {
                "window": 77,
                "last_breakout_at": "2026-07-22 14:30",
                "last_breakout_confirmed": True,
                "last_breakdown_at": "",
                "distance_pct": 0.5,
                "current_ma": 10.0,
            }
        },
    }

    setup = _five_minute_entry_setup(member, threshold=1.5)

    assert setup is not None
    assert setup["confirmed_at"] == "2026-07-22 14:30"
    assert setup["confirmation_bars"] == 0

    member["completed_times"] = ["2026-07-22 14:45", "2026-07-22 14:50"]
    member["ma_crosses"]["77"]["last_breakout_at"] = "2026-07-22 14:50"

    assert _five_minute_entry_setup(member, threshold=1.5) is None


def test_continuation_entry_cannot_execute_at_or_after_1450() -> None:
    row = alert("600001.SH", "breakout", "2026-07-22 14:45", period="5m")
    row.update(
        {
            "alert_type": "confirm",
            "entry_strategy": "higher_timeframe_continuation_5m",
            "continuation_context_ok": True,
            "five_minute_confirmed": True,
        }
    )

    before_cutoff = datetime(2026, 7, 22, 14, 49, tzinfo=ZoneInfo("Asia/Shanghai"))
    at_cutoff = datetime(2026, 7, 22, 14, 50, tzinfo=ZoneInfo("Asia/Shanghai"))

    assert _eligible_alerts([row], before_cutoff, max_age_minutes=10) == [row]
    assert _eligible_alerts([row], at_cutoff, max_age_minutes=10) == []


def test_continuation_5m_accepts_retest_and_opening_variants() -> None:
    base_leader = {
        "completed_ma_state": "above_both",
        "leader_breakout_at": "2026-07-10 10:00",
        "leader_lead_bars": 16,
        "leader_excess_return_pct": 2.0,
        "leader_breakout_volume_ratio": 2.0,
    }
    for key, variant in (
        ("retest", "leader_retest_5m"),
        ("opening_continuation", "opening_continuation_5m"),
    ):
        setup = {
            "variant": variant,
            "confirmed_at": "2026-07-20 09:50",
            "price": 10.5,
            "ma_window": 77,
            "ma_value": 10.2,
            "distance_pct": 0.4,
            "quality_points": 12.0,
        }
        member = {
            "symbol": "600001.SH",
            "name": "龙头股",
            "latest": 10.5,
            "change_pct": 3.0,
            "five_minute_entry_setups": {key: setup},
        }
        rows = _continuation_5m_alerts(
            {"boards": {"BOARD-A": {"name": "强势板块", "members": [member]}}},
            {"boards": {"BOARD-A": {"members": [{"symbol": "600001.SH", **base_leader}]}}},
            {"boards": {"BOARD-A": {"members": [{"symbol": "600001.SH", "completed_ma_state": "above_both"}]}}},
            {"boards": {"BOARD-A": {"members": []}}},
        )

        assert len(rows) == 1
        assert rows[0]["entry_variant"] == variant


def test_continuation_5m_rejects_low_leader_score() -> None:
    setup = {
        "variant": "leader_retest_5m",
        "confirmed_at": "2026-07-20 09:50",
        "price": 10.5,
        "ma_window": 77,
        "ma_value": 10.2,
        "distance_pct": 0.4,
        "quality_points": 15.0,
    }
    member = {
        "symbol": "600001.SH",
        "name": "弱股",
        "latest": 10.5,
        "change_pct": 1.0,
        "five_minute_entry_setups": {"retest": setup},
    }

    rows = _continuation_5m_alerts(
        {"boards": {"BOARD-A": {"members": [member]}}},
        {"boards": {"BOARD-A": {"members": [{"symbol": "600001.SH", "completed_ma_state": "above_both"}]}}},
        {"boards": {"BOARD-A": {"members": [{"symbol": "600001.SH", "completed_ma_state": "above_both"}]}}},
        {"boards": {"BOARD-A": {"members": []}}},
    )

    assert rows == []


def test_continuation_5m_rejects_stock_outside_top_twenty_percent() -> None:
    target = {
        "symbol": "600005.SH",
        "name": "弱势候选",
        "latest": 10.5,
        "change_pct": 1.0,
        "five_minute_entry_setups": {
            "retest": {
                "variant": "leader_retest_5m",
                "confirmed_at": "2026-07-20 09:50",
                "price": 10.5,
                "ma_window": 77,
                "ma_value": 10.2,
                "distance_pct": 0.4,
                "quality_points": 15.0,
            }
        },
    }
    five_members = [
        {"symbol": f"60000{index}.SH", "change_pct": float(6 - index)}
        for index in range(1, 5)
    ] + [target]
    leader = {
        "symbol": "600005.SH",
        "completed_ma_state": "above_both",
        "leader_lead_bars": 16,
        "leader_excess_return_pct": 3.0,
        "leader_breakout_volume_ratio": 4.0,
    }

    rows = _continuation_5m_alerts(
        {"boards": {"BOARD-A": {"members": five_members}}},
        {"boards": {"BOARD-A": {"members": [leader]}}},
        {"boards": {"BOARD-A": {"members": [{"symbol": "600005.SH", "completed_ma_state": "above_both"}]}}},
        {"boards": {"BOARD-A": {"members": []}}},
    )

    assert rows == []

def test_continuation_5m_entry_uses_separate_order_source() -> None:
    session = make_session()
    row = alert("600001.SH", "breakout", "2026-07-20 10:05", period="5m")
    row.update(
        {
            "alert_type": "confirm",
            "entry_strategy": "higher_timeframe_continuation_5m",
            "higher_timeframe_periods": ["15m", "30m"],
            "continuation_context_ok": True,
            "five_minute_confirmed": True,
            "five_minute_distance_pct": 0.8,
        }
    )

    events = execute_auto_alerts(session, [row], now=datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI))

    assert events[0]["status"] == "filled"
    order = session.query(OrderRecord).one()
    assert order.source == "paper_auto_continuation_5m"
    assert "sector_higher_timeframe_continuation_5m" in str(order.reason)
    session.close()


def test_weekly_pullback_setup_requires_prior_strength_and_current_touch() -> None:
    closes = [100.0] * 116 + [112.0, 110.0, 108.0, 106.0, 103.0]
    board = {
        "board_bars": [
            {"trade_date": f"W{index:03d}", "open": close, "high": close + 1, "low": close - 1, "close": close}
            for index, close in enumerate(closes)
        ],
        "board_near_threshold_pct": 2.0,
    }

    result = _weekly_pullback_setup(board, short_ma=77, long_ma=99)

    assert result["ok"] is True
    assert result["ma_window"] in {77, 99}
    assert abs(float(result["distance_pct"])) <= 2.0
    assert result["prior_above_both"] is True
    assert result["approaching"] is True


def test_weekly_pullback_15m_entry_buys_leader_before_board_crosses() -> None:
    closes = [100.0] * 116 + [112.0, 110.0, 108.0, 106.0, 103.0]
    weekly_board = {
        "code": "BOARD-A",
        "name": "测试板块",
        "board_near_threshold_pct": 2.0,
        "board_bars": [
            {"trade_date": f"W{index:03d}", "open": close, "high": close + 1, "low": close - 1, "close": close}
            for index, close in enumerate(closes)
        ],
    }
    completed_times = ["2026-07-20 09:45", "2026-07-20 10:00", "2026-07-20 10:15"]
    cross = {
        "window": 77,
        "last_breakout_at": "2026-07-20 10:00",
        "last_breakout_confirmed": True,
        "last_breakdown_at": "2026-07-18 10:00",
        "distance_pct": 0.8,
        "current_ma": 10.2,
    }
    board_approach = {
        "window": 77,
        "distance_pct": -0.6,
        "current_ma": 100.0,
        "near_now": True,
        "approaching_now": True,
        "approach_direction": "breakout",
    }
    fifteen_board = {
        "code": "BOARD-A",
        "name": "测试板块",
        "board": {"ma_crosses": {"77": board_approach}},
        "board_near_threshold_pct": 2.0,
        "board_completed_times": completed_times,
        "members": [
            {
                "symbol": "600001.SH",
                "name": "率先股",
                "latest": 10.5,
                "change_pct": 2.0,
                "completed_times": completed_times,
                "ma_crosses": {"77": cross},
            }
        ],
    }

    rows = _weekly_pullback_15m_alerts(
        {"boards": {"BOARD-A": weekly_board}},
        {"boards": {"BOARD-A": fifteen_board}},
    )

    assert len(rows) == 1
    assert rows[0]["entry_strategy"] == "weekly_pullback_15m_start"
    assert rows[0]["time"] == "2026-07-20 10:15"
    assert rows[0]["symbol"] == "600001.SH"
    assert rows[0]["board_15m_approaching"] is True
    assert rows[0]["board_15m_distance_pct"] == -0.6

    eligible = _eligible_alerts(
        rows,
        datetime(2026, 7, 20, 10, 17, tzinfo=SHANGHAI),
        max_age_minutes=10,
    )
    assert eligible == rows

    not_approaching = {
        **fifteen_board,
        "board": {"ma_crosses": {"77": {**board_approach, "approaching_now": False}}},
    }
    assert _weekly_pullback_15m_alerts(
        {"boards": {"BOARD-A": weekly_board}},
        {"boards": {"BOARD-A": not_approaching}},
    ) == []


def test_weekly_pullback_15m_entry_is_saved_with_its_strategy_source() -> None:
    session = make_session()
    row = alert("600001.SH", "breakout", "2026-07-20 10:15", period="15m")
    row.update(
        {
            "alert_type": "confirm",
            "entry_strategy": "weekly_pullback_15m_start",
            "weekly_setup_ok": True,
            "board_15m_approaching": True,
            "weekly_ma_window": 77,
            "weekly_distance_pct": 0.5,
            "board_15m_approach_ma": 77,
            "board_15m_distance_pct": -0.6,
        }
    )

    events = execute_auto_alerts(
        session,
        [row],
        now=datetime(2026, 7, 20, 10, 17, tzinfo=SHANGHAI),
    )

    assert events[0]["status"] == "filled"
    order = session.query(OrderRecord).one()
    assert order.source == "paper_auto_weekly_15m"
    assert "sector_weekly_pullback_15m" in str(order.reason)
    session.close()


def test_eligible_alerts_ignore_unclassified_legacy_cross_and_confirmation_events() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    cross = alert("600001.SH", "breakout", "2026-07-20 10:05", context_ok=False)
    cross["trend_confirmed"] = False
    confirmation = {**alert("600002.SH", "breakout", "2026-07-20 10:05"), "alert_type": "confirm"}

    rows = _eligible_alerts([cross, confirmation], now, max_age_minutes=10)

    assert rows == []


def test_eligible_alerts_keep_latest_direction_per_stock() -> None:
    now = datetime(2026, 7, 20, 10, 7, tzinfo=SHANGHAI)
    rows = _eligible_alerts(
        [
            alert("600001.SH", "breakout", "2026-07-20 10:00"),
            alert("600001.SH", "breakdown", "2026-07-20 10:05"),
        ],
        now,
        max_age_minutes=10,
    )

    assert len(rows) == 1
    assert rows[0]["direction"] == "breakdown"


def test_auto_alert_enforces_t1_before_selling_existing_position() -> None:
    session = make_session()
    buy = alert("600001.SH", "breakout", "2026-07-20 10:05")
    buy_now = datetime(2026, 7, 20, 10, 5, tzinfo=SHANGHAI)

    first = execute_auto_alerts(session, [buy], order_amount=100_000, now=buy_now)
    duplicate = execute_auto_alerts(session, [buy], order_amount=100_000, now=buy_now)

    assert first[0]["status"] == "filled"
    assert duplicate == []
    assert session.query(OrderRecord).count() == 1
    assert session.query(FillRecord).count() == 1
    assert session.query(PositionRecord).one().quantity == 10_000
    assert session.query(OrderRecord).one().source == "paper_auto_5m"
    assert "ma_window=77" in str(session.query(OrderRecord).one().reason)

    fill = session.query(FillRecord).one()
    fill.created_at = datetime(2026, 7, 20, 2, 5)
    session.commit()
    same_day_sell = alert("600001.SH", "breakdown", "2026-07-20 10:10")
    blocked = execute_auto_alerts(
        session,
        [same_day_sell],
        order_amount=100_000,
        now=datetime(2026, 7, 20, 10, 10, tzinfo=SHANGHAI),
    )

    assert blocked[0]["status"] == "skipped"
    assert blocked[0]["message"] == "t1_not_sellable"
    assert session.query(OrderRecord).count() == 1
    assert session.query(PositionRecord).one().quantity == 10_000

    next_day_sell = alert("600001.SH", "breakdown", "2026-07-21 09:35")
    sold = execute_auto_alerts(
        session,
        [next_day_sell],
        order_amount=100_000,
        now=datetime(2026, 7, 21, 9, 35, tzinfo=SHANGHAI),
    )

    assert sold[0]["status"] == "filled"
    assert sold[0]["quantity"] == 10_000
    assert session.query(OrderRecord).count() == 2
    assert session.query(OrderRecord).filter(OrderRecord.side == "sell").one().source == "paper_auto_5m"
    assert session.query(PositionRecord).one().quantity == 0
    assert session.query(AuditLogRecord).filter(AuditLogRecord.action == "paper_auto_trade_executed").count() == 2
    session.close()


def test_auto_alert_ignores_breakdown_when_stock_was_never_bought() -> None:
    session = make_session()

    events = execute_auto_alerts(
        session,
        [alert("600001.SH", "breakdown", "2026-07-20 10:05")],
        now=datetime(2026, 7, 20, 10, 5, tzinfo=SHANGHAI),
    )

    assert events == []
    assert session.query(OrderRecord).count() == 0
    assert session.query(AuditLogRecord).count() == 0
    session.close()


def test_auto_alert_never_sells_from_a_15m_breakdown() -> None:
    session = make_session()
    session.add(PositionRecord(symbol="600001.SH", quantity=100, available_quantity=100, avg_cost=Decimal("9")))
    session.commit()

    events = execute_auto_alerts(
        session,
        [alert("600001.SH", "breakdown", "2026-07-21 10:05", period="15m")],
        now=datetime(2026, 7, 21, 10, 5, tzinfo=SHANGHAI),
    )

    assert events == []
    assert session.query(OrderRecord).count() == 0
    assert session.query(PositionRecord).one().quantity == 100
    session.close()


def test_target_order_quantity_uses_a_share_board_lots_without_exceeding_target() -> None:
    quantity = _target_order_quantity(12.34, 100_000)

    assert quantity == 8_100
    assert quantity % 100 == 0
    assert quantity * 12.34 <= 100_000


def test_mobile_trade_label_contains_stock_name_and_symbol() -> None:
    assert _event_stock_label({"name": "宁德时代", "symbol": "300750.SZ"}) == "宁德时代（300750.SZ）"


def test_auto_alert_skips_buy_when_position_exists() -> None:
    session = make_session()
    session.add(PositionRecord(symbol="600001.SH", quantity=100, available_quantity=100, avg_cost=Decimal("9")))
    session.commit()

    events = execute_auto_alerts(
        session,
        [alert("600001.SH", "breakout", "2026-07-20 10:05")],
        order_amount=100_000,
    )

    assert events[0]["status"] == "skipped"
    assert events[0]["message"] == "already_holding"
    assert session.query(OrderRecord).count() == 0
    assert session.query(AuditLogRecord).one().action == "paper_auto_signal_skipped"
    session.close()


def test_auto_alert_limits_active_positions_per_board() -> None:
    session = make_session()
    first_three = [
        alert(f"60000{index}.SH", "breakout", "2026-07-20 10:05", board="BOARD-A")
        for index in range(1, 4)
    ]
    first_events = execute_auto_alerts(session, first_three, order_amount=100_000, max_positions_per_board=3)
    fourth = execute_auto_alerts(
        session,
        [alert("600004.SH", "breakout", "2026-07-20 10:10", board="BOARD-A")],
        order_amount=100_000,
        max_positions_per_board=3,
    )

    assert all(row["status"] == "filled" for row in first_events)
    assert fourth[0]["status"] == "skipped"
    assert fourth[0]["message"] == "max_board_positions_reached"
    assert session.query(PositionRecord).filter(PositionRecord.quantity > 0).count() == 3
    session.close()


def test_auto_alert_limits_total_active_positions() -> None:
    session = make_session()
    session.add(PositionRecord(symbol="600001.SH", quantity=100, available_quantity=100, avg_cost=Decimal("10")))
    session.commit()

    events = execute_auto_alerts(
        session,
        [alert("600002.SH", "breakout", "2026-07-20 10:05", board="BOARD-B")],
        order_amount=100_000,
        max_positions=1,
    )

    assert events[0]["status"] == "skipped"
    assert events[0]["message"] == "max_positions_reached"
    session.close()


def test_mobile_success_payload_does_not_expose_provider_response() -> None:
    payload = _bot_result_payload(
        BotSendResult(
            configured=True,
            ok=True,
            provider="serverchan",
            status="200",
            message='{"readkey":"secret-message-key"}',
        )
    )

    assert payload["message"] == "sent"
