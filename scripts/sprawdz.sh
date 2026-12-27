#!/usr/bin/env bash
# One command: formatting, lint, types, all tests, publication guard, memory-file limits.
set -euo pipefail
cd "$(dirname "$0")/.."
B=.venv/bin; [ -d .venv/Scripts ] && B=.venv/Scripts
"$B/python" scripts/kontrola_publikacji.py --wszystko --historia
"$B/python" scripts/limity.py
"$B/ruff" format --check -q .
"$B/ruff" check -q .
"$B/mypy"
"$B/pytest" -n auto "$@"
echo "Wszystko przechodzi."
