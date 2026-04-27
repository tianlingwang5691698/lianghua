#!/usr/bin/env bash
set -euo pipefail

API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000}"
OUTPUT_PATH="${1:-reports/paper-report.json}"

mkdir -p "$(dirname "$OUTPUT_PATH")"
curl -fsS "$API_BASE_URL/paper/report" -o "$OUTPUT_PATH"
echo "exported $OUTPUT_PATH"
