#!/usr/bin/env bash
# Start everything without Docker: the services, the demo data and the web app.
# Then open http://localhost:5173. Ctrl-C stops all of it. Service log: .dev/stack.log
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/python ]; then
  echo "No .venv yet. Create it first (README, Quick start, Without Docker)." >&2
  exit 1
fi
for port in 8000 5173; do
  if lsof -iTCP:"$port" -sTCP:LISTEN -nP >/dev/null 2>&1; then
    echo "Port $port is in use. Is the app (or its Docker version) already running?" >&2
    exit 1
  fi
done
[ -d web/node_modules ] || npm --prefix web ci

mkdir -p .dev
./scripts/dev.sh >.dev/stack.log 2>&1 &
stack=$!
trap 'kill "$stack" 2>/dev/null || true; wait "$stack" 2>/dev/null || true' EXIT
trap 'exit 130' INT TERM

echo "Starting the services..."
for _ in $(seq 1 60); do
  # /health/all answers "ok" once every service does.
  if curl -fs http://localhost:8000/health/all 2>/dev/null | grep -q '"status": *"ok"'; then ready=1; break; fi
  kill -0 "$stack" 2>/dev/null || break
  sleep 1
done
if [ -z "${ready:-}" ]; then
  echo "The services did not start. Last lines of .dev/stack.log:" >&2
  tail -20 .dev/stack.log >&2
  exit 1
fi

.venv/bin/python scripts/seed_demo.py
echo
echo "Ready: http://localhost:5173 (accounts: README, Demo accounts). Ctrl-C stops everything."
npm --prefix web run dev -- --strictPort
