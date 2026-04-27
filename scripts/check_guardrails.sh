#!/usr/bin/env bash
set -euo pipefail

fail() {
  echo "guardrail failed: $1"
  exit 1
}

grep -q '^LIVE_TRADING_ENABLED=false$' .env.example || fail "LIVE_TRADING_ENABLED must default false"
grep -q '^QMT_ENABLED=false$' .env.example || fail "QMT_ENABLED must default false"
grep -q 'qmt adapter disabled' packages/broker/qmt.py || fail "QMT adapter must reject while disabled"
grep -q 'qmt adapter not implemented' packages/broker/qmt.py || fail "QMT adapter must not execute orders"

if rg -n '实盘下单|live order|place live|QMT下单|qmt order' apps/web apps/api packages; then
  fail "live/QMT order UI or execution text found"
fi

echo "guardrails ok"
