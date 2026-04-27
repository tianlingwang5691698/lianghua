#!/usr/bin/env bash
set -euo pipefail

API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000}"
REPORT_PATH="${REPORT_PATH:-reports/paper-report.json}"

./scripts/check_config.sh
./scripts/migrate_db.sh

curl -fsS "$API_BASE_URL/health" >/dev/null || {
  echo "API is not ready: $API_BASE_URL"
  echo "start it with: ./scripts/run_api.sh"
  exit 1
}

curl -fsS -X POST "$API_BASE_URL/paper/run-sample" >/dev/null
./scripts/export_paper_report.sh "$REPORT_PATH"
echo "acceptance completed"
