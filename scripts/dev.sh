#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "$0")/.." && pwd)"

cd "$root_dir"

docker compose up -d postgres redis
./scripts/migrate_db.sh

cleanup() {
  jobs -pr | xargs -r kill
}
trap cleanup EXIT INT TERM

PYTHONPATH=.:apps/api uvicorn app.main:app --reload --port 8000 --app-dir apps/api &
(
  cd apps/web
  npm run dev
) &

wait
