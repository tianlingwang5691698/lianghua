from packages.strategies.short_quick_v1 import _daily_ignition_ok
from packages.strategies.short_quick_v1 import _to_row
from packages.strategies.short_quick_v1 import short_quick_v1_signals


def make_rows(closes: list[float], volumes: list[float] | None = None) -> list[dict[str, object]]:
    rows = []
    volumes = volumes or [1000.0 for _ in closes]
    for index, close in enumerate(closes):
        rows.append({
            "symbol": "000001.SZ",
            "trade_date": f"2026-01-01 09:{index:02d}:00",
            "open": close * 0.995,
            "high": close * 1.002,
            "low": close * 0.995,
            "close": close,
            "volume": volumes[index],
            "amount": close * volumes[index],
        })
    return rows


def make_session_rows(session_closes: list[list[float]], session_volumes: list[list[float]] | None = None) -> list[dict[str, object]]:
    rows = []
    for day_index, closes in enumerate(session_closes, start=1):
        volumes = session_volumes[day_index - 1] if session_volumes else [1000.0 for _ in closes]
        for bar_index, close in enumerate(closes):
            rows.append({
                "symbol": "000001.SZ",
                "trade_date": f"2026-02-{day_index:02d} 10:{bar_index:02d}:00",
                "open": close * 0.995,
                "high": close * 1.006,
                "low": close * 0.994,
                "close": close,
                "volume": volumes[bar_index],
                "amount": close * volumes[bar_index],
            })
    return rows


def test_short_quick_buys_compact_volume_reclaim_and_exits_fast() -> None:
    base = [10 + index * 0.02 for index in range(45)]
    closes = base + [10.98, 11.08, 11.25, 11.20]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        target_pct=0.015,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]
    assert signals[0].quality_label in {"超短强", "超短观察"}
    assert "short quick v1" in signals[0].reason


def test_short_quick_rejects_overheated_chase() -> None:
    base = [10 + index * 0.01 for index in range(45)]
    closes = base + [12.5, 12.7, 12.8]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        max_chase_pct=0.02,
    )

    assert signals == []


def test_short_quick_requires_pre_breakout_consolidation() -> None:
    closes = [10 + index * 0.08 for index in range(45)] + [13.65, 13.95, 14.05]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2600

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        max_chase_pct=0.2,
        max_consolidation_range_pct=0.03,
    )

    assert signals == []


def test_short_quick_requires_ma_slope_quality() -> None:
    closes = [14 - index * 0.04 for index in range(45)] + [12.25, 12.42, 12.50]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2600

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=-0.02,
        max_chase_pct=0.2,
        max_consolidation_range_pct=0.2,
        min_ma13_slope=0.01,
        min_ma34_slope=0.01,
    )

    assert signals == []


def test_short_quick_can_delay_trailing_exit_for_high_return_search() -> None:
    closes = [10 + index * 0.02 for index in range(45)] + [10.98, 11.08, 11.25, 11.18, 11.60, 12.05]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        target_pct=0.08,
        max_hold_bars=10,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
        trailing_activation_pct=0.08,
        trailing_giveback_pct=0.035,
        momentum_exit_min_return_pct=0.06,
    )

    assert signals[0].side.value == "buy"
    assert signals[1].price / signals[0].price - 1 >= 0.07


def test_short_quick_can_take_profit_when_bar_high_touches_target() -> None:
    closes = [10 + index * 0.02 for index in range(45)] + [10.98, 11.08, 11.12]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500
    rows = make_rows(closes, volumes)
    rows[46]["high"] = 11.98

    signals = short_quick_v1_signals(
        rows,
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        target_pct=0.08,
        intrabar_target_enabled=True,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
    )

    assert signals[1].side.value == "sell"
    assert signals[1].price == signals[0].price * 1.08
    assert "intrabar" in signals[1].reason


def test_short_quick_target_stop_time_mode_ignores_early_momentum_exit() -> None:
    closes = [10 + index * 0.02 for index in range(45)] + [10.98, 11.08, 11.00, 11.20]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    managed = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        target_pct=0.08,
        stop_loss_pct=0.08,
        max_hold_bars=10,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
        momentum_exit_min_return_pct=-1.0,
    )
    target_only = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        target_pct=0.08,
        stop_loss_pct=0.08,
        max_hold_bars=3,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
        momentum_exit_min_return_pct=-1.0,
        exit_mode="target_stop_time",
    )

    assert len(managed) == 1
    assert "time exit" in target_only[1].reason


def test_short_quick_can_require_trend_pullback_before_entry() -> None:
    base = [10 + index * 0.02 for index in range(45)]
    closes = base + [10.98, 11.08, 11.25]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
        pullback_lookback=3,
        pullback_ma_pct=-0.08,
    )

    assert signals == []


def test_short_quick_can_filter_weak_recent_momentum() -> None:
    base = [10 + index * 0.02 for index in range(45)]
    closes = base + [10.98, 11.08, 11.25]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
        momentum_lookback=4,
        min_momentum_pct=0.5,
    )

    assert signals == []


def test_short_quick_can_protect_profit_with_breakeven_floor() -> None:
    closes = [10 + index * 0.02 for index in range(45)] + [10.98, 11.08, 11.25, 11.10]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=0.0,
        target_pct=0.08,
        stop_loss_pct=0.08,
        max_hold_bars=10,
        max_chase_pct=0.08,
        max_consolidation_range_pct=0.12,
        trailing_activation_pct=0.08,
        breakeven_activation_pct=0.012,
        breakeven_floor_pct=0.015,
    )

    assert signals[1].side.value == "sell"
    assert "breakeven" in signals[1].reason


def test_short_quick_accepts_soft_trend_when_enabled() -> None:
    closes = [10 + index * 0.015 for index in range(45)] + [10.88, 10.98, 11.08]
    volumes = [1000.0 for _ in closes]
    volumes[45] = 2500

    signals = short_quick_v1_signals(
        make_rows(closes, volumes),
        min_volume_ratio=1.05,
        min_reclaim_pct=-0.01,
        max_chase_pct=0.12,
        max_consolidation_range_pct=0.16,
        allow_soft_trend=True,
    )

    assert signals


def test_short_quick_can_buy_breakout_retest_instead_of_fresh_breakout() -> None:
    closes = [10 + index * 0.02 for index in range(45)] + [11.25, 11.02, 11.18, 11.45]
    volumes = [1000.0 for _ in closes]
    volumes[47] = 2600
    rows = make_rows(closes, volumes)
    rows[45]["high"] = 11.30
    rows[47]["high"] = 11.18
    rows[47]["low"] = 10.88

    without_retest = short_quick_v1_signals(
        rows,
        min_volume_ratio=1.05,
        min_reclaim_pct=0.01,
        max_chase_pct=0.1,
        max_consolidation_range_pct=0.12,
        allow_soft_trend=True,
    )
    with_retest = short_quick_v1_signals(
        rows,
        min_volume_ratio=1.05,
        min_reclaim_pct=0.01,
        max_chase_pct=0.1,
        max_consolidation_range_pct=0.12,
        allow_soft_trend=True,
        retest_lookback=3,
        retest_tolerance_pct=0.012,
    )

    assert without_retest == []
    assert with_retest[0].side.value == "buy"


def test_short_quick_daily_ignition_filter_uses_prior_completed_session() -> None:
    sessions = [
        [10.0 + day * 0.10 + step * 0.01 for step in range(8)]
        for day in range(4)
    ]
    sessions.append([10.6, 10.72, 10.86, 11.02, 11.18, 11.36, 11.54, 11.72])
    sessions.append([11.76, 11.82, 11.9, 12.0, 12.1, 12.18, 12.26, 12.34])
    volumes = [[1000.0 for _ in day] for day in sessions]
    volumes[4] = [2200.0 for _ in sessions[4]]

    rows = make_session_rows(sessions, volumes)
    parsed = [row for row in (_to_row(row) for row in rows) if row is not None]

    assert _daily_ignition_ok(
        parsed,
        40,
        lookback_sessions=2,
        min_return_pct=0.04,
        min_volume_ratio=1.5,
        max_bars_after=12,
    ) is True
    assert _daily_ignition_ok(
        parsed,
        40,
        lookback_sessions=2,
        min_return_pct=0.12,
        min_volume_ratio=2.5,
        max_bars_after=12,
    ) is False
