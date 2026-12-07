#!/usr/bin/env bash
# harness/run.sh [scenario ...] [--times N] [--jobs J] [--model M] [-v]
# Runs the nsit eval scenarios headlessly with `claude -p`, the way ./try-plugin runs the plugin.
# Uses your own Claude usage: every scenario starts 1-3 Claude sessions.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
command -v claude >/dev/null || { echo "Claude Code is not installed"; exit 1; }
exec python3 "$here/run.py" "$@"
