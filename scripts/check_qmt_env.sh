#!/usr/bin/env bash
set -euo pipefail

ENV_FILE="${ENV_FILE:-.env}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "QMT environment check"

PYTHONPATH="apps/api:." "$PYTHON_BIN" - <<PY
from pathlib import Path

from apps.api.app.core.config import Settings
from apps.api.app.core.qmt_env_check import format_qmt_env_status, run_qmt_env_checks

env_file = Path("$ENV_FILE")
settings = Settings(_env_file=env_file if env_file.exists() else None)
print(format_qmt_env_status(run_qmt_env_checks(settings)))
PY
