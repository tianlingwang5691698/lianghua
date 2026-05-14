from packages.strategies.swing_pullback_60m import _reversal_confirmed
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
