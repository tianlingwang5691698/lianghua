#!/usr/bin/env bash
set -euo pipefail

./scripts/test.sh
(
  cd apps/web
  npm ci
  npm audit --audit-level=moderate
  npm run build
)
