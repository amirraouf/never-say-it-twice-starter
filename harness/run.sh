#!/usr/bin/env bash
# harness/run.sh [scenario ...] [--times N] [--jobs J] [--model M] [-v]
# Runs the nsit eval scenarios headlessly with `claude -p`, the way ./try-plugin runs the plugin.
# Uses your own Claude usage: every scenario starts 1-3 Claude sessions.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
command -v claude >/dev/null || { echo "Claude Code is not installed"; exit 1; }
# Use the repo's .venv (Python 3.13+) when it exists; lib.py also puts it first on PATH for the hooks.
py="$here/../.venv/bin/python3"
[ -x "$py" ] || py=python3
exec "$py" "$here/run.py" "$@"
