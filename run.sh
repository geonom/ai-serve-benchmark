#!/bin/sh
# Started by ai-serve (Apps & Services) or by hand: the results pages on loopback.
cd "$(dirname "$0")" || exit 1
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
exec "$PY" -m ai_serve_benchmark serve --port "${PORT:-8097}"
