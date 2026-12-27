#!/usr/bin/env bash
# Start of every session: dependencies, commit guard, short end-to-end test.
set -euo pipefail
cd "$(dirname "$0")/.."
git config core.hooksPath .githooks
PYTHON_ARG=(); [ -x /usr/bin/python3.12 ] && PYTHON_ARG=(--python /usr/bin/python3.12)
uv sync --frozen -q "${PYTHON_ARG[@]}"
B=.venv/bin; [ -d .venv/Scripts ] && B=.venv/Scripts
"$B/python" scripts/kontrola_publikacji.py --wszystko
"$B/pytest" -m "dymny" || { echo "Test całości NIE przechodzi: napraw przed dalszą pracą."; exit 1; }
echo; echo "Gotowe. Następny krok: docs/postep.md, sekcja „Teraz”."
