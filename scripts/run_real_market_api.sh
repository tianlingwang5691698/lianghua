#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH=apps/api
export MARKET_DATA_PROVIDER=akshare
export AKSHARE_ENABLED=true
export DATABASE_URL="${DATABASE_URL:-sqlite:///$PWD/local-dev-18082.db}"

python3 -m uvicorn app.main:app --host 127.0.0.1 --port 18082
