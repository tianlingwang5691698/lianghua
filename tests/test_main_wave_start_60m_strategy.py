from packages.strategies.main_wave_start_60m import main_wave_start_60m_signals


def make_rows(closes: list[float], volumes: list[float] | None = None) -> list[dict[str, object]]:
    volumes = volumes or [1000.0 for _ in closes]
    rows = []
    for index, close in enumerate(closes):
        rows.append({
            "symbol": "300750.SZ",
            "trade_date": f"2026-01-{index // 4 + 1:02d} {9 + index % 4:02d}:30:00",
            "open": close * 0.995,
            "high": close * 1.004,
            "low": close * 0.985,
            "close": close,
            "volume": volumes[index],
        })
    return rows


def test_main_wave_start_buys_confirmed_breakout_retest_and_exits() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.015, base[-1] * 1.05, base[-1] * 1.10, base[-1] * 1.13, base[-1] * 1.22]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-3] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.035,
        max_failed_retest_pct=0.04,
        confirmation_breakout_pct=0.002,
        target_pct=0.06,
        stop_loss_pct=0.03,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]
    assert "retest confirmation" in signals[0].reason


def test_main_wave_start_rejects_failed_retest() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 0.96, base[-1] * 1.05]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-1] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.035,
        max_failed_retest_pct=0.02,
    )

    assert signals == []


def test_main_wave_start_can_require_rebound_after_retest() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.012, base[-1] * 1.018]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-1] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.035,
        max_failed_retest_pct=0.04,
        confirmation_breakout_pct=0.002,
        min_retest_rebound_pct=0.05,
    )

    assert signals == []


def test_main_wave_start_allows_semi_confirmation_without_deep_retest() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.045, base[-1] * 1.075, base[-1] * 1.14]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-2] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.005,
        max_failed_retest_pct=0.02,
        confirmation_breakout_pct=0.002,
        semi_confirmation_enabled=True,
        min_hold_above_breakout_bars=2,
        target_pct=0.06,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]


def test_main_wave_start_rejects_semi_confirmation_failed_hold() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 0.97, base[-1] * 1.075]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-1] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        semi_confirmation_enabled=True,
        min_hold_above_breakout_bars=2,
        max_failed_retest_pct=0.02,
    )

    assert signals == []


def test_main_wave_start_allows_continuation_entry_after_shallow_pause() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.055, base[-1] * 1.052, base[-1] * 1.082, base[-1] * 1.15]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-2] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=4,
        retest_tolerance_pct=0.001,
        max_failed_retest_pct=0.02,
        confirmation_breakout_pct=0.01,
        semi_confirmation_enabled=False,
        continuation_entry_enabled=True,
        continuation_lookback=3,
        continuation_min_gain_pct=0.018,
        continuation_max_pullback_pct=0.05,
        target_pct=0.06,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]


def test_main_wave_start_exits_early_failed_follow_through() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.015, base[-1] * 1.05, base[-1] * 1.045, base[-1] * 1.038]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-3] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.035,
        max_failed_retest_pct=0.04,
        confirmation_breakout_pct=0.002,
        early_failure_bars=2,
        early_failure_return_pct=0.0,
        early_failure_peak_pct=0.018,
        stop_loss_pct=0.08,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]
    assert "early failure" in signals[1].reason


def test_main_wave_start_locks_profit_after_giveback() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.015, base[-1] * 1.05, base[-1] * 1.09, base[-1] * 1.045]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-3] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.035,
        max_failed_retest_pct=0.04,
        confirmation_breakout_pct=0.002,
        profit_lock_activation_pct=0.035,
        profit_lock_floor_pct=0.018,
        target_pct=0.20,
        stop_loss_pct=0.08,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]
    assert "profit lock" in signals[1].reason


def test_main_wave_start_uses_intrabar_high_for_profit_protection() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.015, base[-1] * 1.05, base[-1] * 1.025, base[-1] * 1.023, base[-1] * 1.021]
    rows = make_rows(trend + base + breakout)
    rows[-4]["volume"] = 3000
    rows[-3]["high"] = float(rows[-3]["close"]) * 1.08

    signals = main_wave_start_60m_signals(
        rows,
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        confirmation_lookback=3,
        retest_tolerance_pct=0.035,
        max_failed_retest_pct=0.04,
        confirmation_breakout_pct=0.002,
        breakeven_activation_pct=0.02,
        breakeven_floor_pct=0.03,
        target_pct=0.20,
        stop_loss_pct=0.08,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]
    assert "breakeven floor" in signals[1].reason


def test_main_wave_start_rejects_loose_base() -> None:
    closes = [10 + index * 0.03 for index in range(60)] + [11.2, 12.1, 11.3, 12.2, 11.4, 12.3, 11.5, 12.4, 12.8]
    volumes = [1000.0 for _ in closes]
    volumes[-1] = 2600

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=8,
        compression_lookback=8,
        max_compression_pct=0.03,
        min_volume_ratio=1.1,
    )

    assert signals == []
