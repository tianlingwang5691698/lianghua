from packages.strategies.swing_pullback_60m import _reversal_confirmed
from packages.strategies.swing_pullback_60m import _reclaim_entry_confirmed
from packages.strategies.swing_pullback_60m import _Row


def test_swing_pullback_reversal_confirmation_requires_volume_and_reclaim() -> None:
    bars = [
        _Row("300750.SZ", "2026-01-01 10:30:00", 10.0, 10.4, 9.8, 10.2, 1000),
        _Row("300750.SZ", "2026-01-01 11:30:00", 10.3, 10.5, 10.0, 10.1, 1000),
        _Row("300750.SZ", "2026-01-01 13:30:00", 10.05, 10.6, 10.0, 10.52, 1800),
    ]
    volume_ma = [1000.0, 1000.0, 1000.0]

    assert _reversal_confirmed(bars, 2, volume_ma, 1.2, 0.0) is True
    assert _reversal_confirmed(bars, 2, volume_ma, 2.0, 0.0) is False


def test_swing_pullback_reclaim_entry_confirms_ma13_reclaim() -> None:
    bars = [
        _Row("300750.SZ", "2026-01-01 10:30:00", 10.0, 10.2, 9.9, 10.1, 1000),
        _Row("300750.SZ", "2026-01-01 11:30:00", 10.1, 10.3, 10.0, 10.2, 1000),
        _Row("300750.SZ", "2026-01-01 13:30:00", 10.2, 10.25, 10.05, 10.08, 1000),
        _Row("300750.SZ", "2026-01-01 14:30:00", 10.06, 10.55, 10.02, 10.5, 1500),
    ]
    ma13 = [10.0, 10.1, 10.15, 10.2]
    ma34 = [9.8, 9.9, 10.0, 10.05]
    volume_ma = [1000.0, 1000.0, 1000.0, 1000.0]

    assert _reclaim_entry_confirmed(bars, 3, ma13, ma34, volume_ma, 3, 0.02, 0.01, 1.2) is True
    assert _reclaim_entry_confirmed(bars, 3, ma13, ma34, volume_ma, 3, 0.02, 0.01, 2.0) is False
