#!/bin/sh
set -eu
cd "$(dirname "$0")"
python_bin="${PYTHON:-python3}"
case "${1:-server}" in
  server) exec "$python_bin" -m uvicorn src.server:app --port 9012 ;;
  test)
    "$python_bin" -m coverage run --branch --source=src -m pytest -q
    exec "$python_bin" -m coverage report -m
    ;;
  *) echo "Use: ./run.sh [server|test]" >&2; exit 2 ;;
esac
