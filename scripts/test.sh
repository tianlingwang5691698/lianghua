#!/usr/bin/env bash
set -euo pipefail

python3 -m compileall apps/api packages
PYTHONPATH=.:apps/api python3 -m pytest tests
./scripts/check_memory.sh
