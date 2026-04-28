#!/usr/bin/env bash
set -euo pipefail

PYTHONPATH=.:apps/api python3 scripts/warm_market_cache.py "$@"
