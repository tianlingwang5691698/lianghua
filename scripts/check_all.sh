#!/usr/bin/env bash
set -euo pipefail

./scripts/check_config.sh
./scripts/check_guardrails.sh
./scripts/test.sh
(
  cd apps/web
  npm ci
  npm run test:safety
  npm audit --audit-level=moderate
  npm run build
)
