#!/bin/sh
# Sets up what the benchmark needs to measure (ai-serve runs this only after the owner's yes; by hand: sh setup.sh).
# The results pages need nothing of it. Everything lands in this folder's .venv, Chromium in Playwright's own cache
# (~/.cache/ms-playwright); nothing outside is changed. Java needs a JDK and bubblewrap from the system: only checked.
set -eu
cd "$(dirname "$0")"

if command -v uv >/dev/null 2>&1; then
    [ -x .venv/bin/python ] || uv venv --quiet .venv
    uv pip install --quiet --python .venv/bin/python pillow playwright
else
    [ -x .venv/bin/python ] || python3 -m venv .venv
    .venv/bin/python -m pip install --quiet --upgrade pillow playwright
fi
echo "Pillow and Playwright are in .venv"

.venv/bin/python -m playwright install chromium
echo "Chromium for the code, web page and game tasks is installed"

missing=""
command -v javac >/dev/null 2>&1 || missing="$missing a JDK (javac)"
[ "$(uname -s)" = Linux ] && ! command -v bwrap >/dev/null 2>&1 && missing="$missing bubblewrap (bwrap)"
[ "$(uname -s)" = Linux ] || missing="$missing Linux"
if [ -n "$missing" ]; then
    echo "The Java task is skipped on this machine; it needs:$missing"
else
    echo "The Java task can run"
fi
echo "Done. A run: .venv/bin/python -m ai_serve_benchmark run --schnelltest --model <model>"
