#!/usr/bin/env bash
set -euo pipefail

ENV_FILE="${ENV_FILE:-.env}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "QMT environment check"
echo "OS=$(uname -s) $(uname -m)"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "OS_NOTE=QMT usually runs on Windows with miniQMT/xtquant"
else
  echo "OS_NOTE=macOS detected; QMT/miniQMT Python trading is usually Windows-only"
fi

if [[ -f "$ENV_FILE" ]]; then
  qmt_client_path="$(grep '^QMT_CLIENT_PATH=' "$ENV_FILE" | cut -d= -f2- || true)"
  qmt_account_id="$(grep '^QMT_ACCOUNT_ID=' "$ENV_FILE" | cut -d= -f2- || true)"
else
  qmt_client_path=""
  qmt_account_id=""
fi

if [[ -n "$qmt_client_path" && -e "$qmt_client_path" ]]; then
  echo "QMT_CLIENT_PATH=exists"
else
  echo "QMT_CLIENT_PATH=missing_or_not_set"
fi

if [[ -n "$qmt_account_id" ]]; then
  echo "QMT_ACCOUNT_ID=set"
else
  echo "QMT_ACCOUNT_ID=missing"
fi

"$PYTHON_BIN" - <<'PY'
try:
    import xtquant  # noqa: F401
    print("XTQUANT=installed")
except Exception as exc:
    print(f"XTQUANT=missing:{type(exc).__name__}")
PY

echo "LIVE_ORDER_EXECUTION=disabled_by_project_rule"
