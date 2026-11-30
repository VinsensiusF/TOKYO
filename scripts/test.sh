#!/usr/bin/env bash
# Runs the test suite inside the TOKYO image (same Python + libraries as production).
#   scripts/test.sh             offline tests: no Google, no AI, no network (~1 min)
#   scripts/test.sh -m e2e      end-to-end: real AI + real Google Calendar
#                               (creates one "🧪 TOKYO e2e" event and deletes it)
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose build -q web
exec docker compose run --rm --no-deps -T web sh -c \
  "pip install -q --user --no-warn-script-location -r requirements-dev.txt && python -m pytest $*"
