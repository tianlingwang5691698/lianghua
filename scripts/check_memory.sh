#!/usr/bin/env bash
set -euo pipefail

test -f docs/memory/decisions.md
test -f docs/memory/rejected.md
test -f docs/memory/changes.md

echo "memory files ok"
