from packages.strategies.volume_retest_60m import _Row
from packages.strategies.volume_retest_60m import _volume_retest_setup


def test_volume_retest_setup_requires_breakout_retest_and_restart() -> None:
    bars = []
    for index in range(25):
        close = 10.0 + index * 0.01
        bars.append(_Row("300750.SZ", f"2026-01-01 {index:02d}:30:00", close * 0.99, close * 1.01, close * 0.99, close, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 10:30:00", 10.2, 10.8, 10.15, 10.75, 2000))
    bars.append(_Row("300750.SZ", "2026-01-02 11:30:00", 10.74, 10.8, 10.55, 10.62, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 13:30:00", 10.6, 10.78, 10.52, 10.7, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 14:30:00", 10.72, 11.0, 10.7, 10.92, 1500))
    volume_ma = [1000.0] * len(bars)

    result = _volume_retest_setup(
        bars,
        28,
        volume_ma,
        breakout_lookback=20,
        retest_lookback=5,
        min_breakout_pct=0.01,
        min_breakout_volume_ratio=1.5,
        retest_tolerance_pct=0.03,
        max_failed_retest_pct=0.025,
        restart_breakout_pct=0.0,
        min_restart_volume_ratio=1.2,
        min_restart_body_pct=0.004,
        min_retest_rebound_pct=0.012,
        min_retest_close_hold_pct=-0.01,
    )

    assert result is not None
    assert result["breakout_volume_ratio"] == 2.0
    assert result["restart_body_pct"] > 0.004


def test_volume_retest_setup_rejects_failed_platform() -> None:
    bars = []
    for index in range(25):
        close = 10.0 + index * 0.01
        bars.append(_Row("300750.SZ", f"2026-01-01 {index:02d}:30:00", close * 0.99, close * 1.01, close * 0.99, close, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 10:30:00", 10.2, 10.8, 10.15, 10.75, 2000))
    bars.append(_Row("300750.SZ", "2026-01-02 11:30:00", 10.74, 10.8, 10.0, 10.2, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 13:30:00", 10.2, 10.78, 10.1, 10.7, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 14:30:00", 10.72, 11.0, 10.7, 10.92, 1500))
    volume_ma = [1000.0] * len(bars)

    result = _volume_retest_setup(
        bars,
        28,
        volume_ma,
        breakout_lookback=20,
        retest_lookback=5,
        min_breakout_pct=0.01,
        min_breakout_volume_ratio=1.5,
        retest_tolerance_pct=0.03,
        max_failed_retest_pct=0.025,
        restart_breakout_pct=0.0,
        min_restart_volume_ratio=1.2,
        min_restart_body_pct=0.004,
        min_retest_rebound_pct=0.012,
        min_retest_close_hold_pct=-0.01,
    )

    assert result is None


def test_volume_retest_setup_rejects_weak_restart_body() -> None:
    bars = []
    for index in range(25):
        close = 10.0 + index * 0.01
        bars.append(_Row("300750.SZ", f"2026-01-01 {index:02d}:30:00", close * 0.99, close * 1.01, close * 0.99, close, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 10:30:00", 10.2, 10.8, 10.15, 10.75, 2000))
    bars.append(_Row("300750.SZ", "2026-01-02 11:30:00", 10.74, 10.8, 10.55, 10.62, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 13:30:00", 10.6, 10.78, 10.52, 10.7, 1000))
    bars.append(_Row("300750.SZ", "2026-01-02 14:30:00", 10.90, 11.0, 10.88, 10.92, 1500))
    volume_ma = [1000.0] * len(bars)

    result = _volume_retest_setup(
        bars,
        28,
        volume_ma,
        breakout_lookback=20,
        retest_lookback=5,
        min_breakout_pct=0.01,
        min_breakout_volume_ratio=1.5,
        retest_tolerance_pct=0.03,
        max_failed_retest_pct=0.025,
        restart_breakout_pct=0.0,
        min_restart_volume_ratio=1.2,
        min_restart_body_pct=0.004,
        min_retest_rebound_pct=0.012,
        min_retest_close_hold_pct=-0.01,
    )

    assert result is None
