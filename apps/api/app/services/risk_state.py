from dataclasses import dataclass

from app.core.config import settings


@dataclass
class ManualStopState:
    enabled: bool = settings.manual_stop


manual_stop_state = ManualStopState()


def get_manual_stop() -> bool:
    return manual_stop_state.enabled


def set_manual_stop(enabled: bool) -> bool:
    manual_stop_state.enabled = enabled
    return manual_stop_state.enabled
