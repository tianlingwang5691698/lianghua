#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../apps/api"

PYTHONPATH=../..:. "${PYTHON_BIN:-python3}" - <<'PY'
from pathlib import Path
import sys

from app.core.config import settings
from app.core.config_check import format_config_status, run_config_checks

errors = run_config_checks(settings, Path("../../.env"))
print(format_config_status(settings, errors))
sys.exit(1 if errors else 0)
PY
