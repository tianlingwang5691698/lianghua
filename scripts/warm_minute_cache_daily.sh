#!/usr/bin/env bash
set -euo pipefail

PROVIDER="${PROVIDER:-tencent}"
PERIODS="${PERIODS:-1m,5m,15m,30m,60m}"
LIMIT="${LIMIT:-20000}"
SYMBOL_ARGS=()
if [[ -n "${SYMBOLS:-}" ]]; then
  SYMBOL_ARGS=(--symbols "$SYMBOLS")
fi

IFS=',' read -ra PERIOD_LIST <<< "$PERIODS"
for period in "${PERIOD_LIST[@]}"; do
  ./scripts/warm_market_cache.sh \
    --provider "$PROVIDER" \
    --allow-network \
    --period "$period" \
    --limit "$LIMIT" \
    "${SYMBOL_ARGS[@]}"
done
