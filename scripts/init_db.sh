#!/usr/bin/env bash
set -euo pipefail

PYTHONPATH=.:apps/api python3 -m app.core.init_db
