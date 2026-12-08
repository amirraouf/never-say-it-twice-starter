#!/usr/bin/env bash
# demo/setup.sh [folder]: build the demo project (a small todo service) for recording the video.
# Default folder: ~/nsit-demo/todo-service. It must not exist yet. Prints the folder.
# Then run: ./try-plugin <folder>
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
dest="${1:-$HOME/nsit-demo/todo-service}"
if [ -e "$dest" ]; then
  echo "$dest already exists. Remove it first to start the demo over: rm -rf \"$dest\"" >&2
  exit 1
fi
mkdir -p "$dest"
cp -R "$repo/harness/fixture/." "$dest/"
cd "$dest"
# The fixture carries the harness's logging hook; the demo project is the plain service.
rm -rf .harness claude-settings.local.json
mv gitignore.txt .gitignore
# An obviously fake token, so the demo can show it never reaches what the plugin keeps. Keep .env off screen.
printf 'API_TOKEN=demo-fake-token-0123456789\n' > .env
git init -q -b main
git add -A
git commit -qm "todo service"
echo "$dest"
