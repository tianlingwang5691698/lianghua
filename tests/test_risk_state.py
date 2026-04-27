from app.services.risk_state import get_manual_stop, set_manual_stop


def test_manual_stop_runtime_state_can_change() -> None:
    set_manual_stop(False)
    assert get_manual_stop() is False

    set_manual_stop(True)
    assert get_manual_stop() is True

    set_manual_stop(False)
