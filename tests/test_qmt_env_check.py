from pathlib import Path

from apps.api.app.core.config import Settings
from apps.api.app.core.qmt_env_check import format_qmt_env_status, run_qmt_env_checks


def test_qmt_env_check_reports_missing_defaults() -> None:
    rows = dict(run_qmt_env_checks(Settings(_env_file=None)))

    assert rows["QMT_ENABLED"] == "false"
    assert rows["QMT_CLIENT_PATH"] == "missing_or_not_set"
    assert rows["QMT_ACCOUNT_ID"] == "missing"
    assert rows["LIVE_ORDER_EXECUTION"] == "disabled_by_project_rule"


def test_qmt_env_check_reports_configured_path(tmp_path: Path) -> None:
    client_path = tmp_path / "qmt"
    client_path.mkdir()
    settings = Settings(_env_file=None, qmt_account_id="paper", qmt_client_path=str(client_path))

    rows = dict(run_qmt_env_checks(settings))

    assert rows["QMT_CLIENT_PATH"] == "exists"
    assert rows["QMT_ACCOUNT_ID"] == "set"
    assert "QMT_CLIENT_PATH=exists" in format_qmt_env_status(list(rows.items()))
