#!/usr/bin/env bash
# demo/stage.sh <step> [folder]: the between-scene changes, so each takes one short command on camera.
#   tag        the redesign ships: commit web/redesign/ and tag v2.0.0 (scene 4)
#   teammate   a teammate adds a test tip to CLAUDE.md by hand (scene 5)
#   rename     scripts/build.sh is renamed to scripts/build-all.sh (optional stale-rule scene)
set -euo pipefail
step="${1:?usage: demo/stage.sh tag|teammate|rename [folder]}"
cd "${2:-$HOME/nsit-demo/todo-service}"
case "$step" in
  tag)
    mkdir -p web/redesign
    printf 'const TITLE = "Todos";\n\nfunction renderPage(root) {\n  root.innerHTML = `<main><h1>${TITLE}</h1></main>`;\n}\n\nmodule.exports = { renderPage };\n' > web/redesign/page.js
    git add web/redesign && git commit -qm "redesign: new todo page"
    git tag -a v2.0.0 -m "v2.0.0: redesign shipped"
    git log --oneline --decorate -2 ;;
  teammate)
    printf '\nRun the tests with `FAST=1 DB_MODE=memory make test` to keep them quick.\n' >> CLAUDE.md
    git -c user.name="Lena (teammate)" commit -qam "CLAUDE.md: quick test tip"
    tail -2 CLAUDE.md ;;
  rename)
    git mv scripts/build.sh scripts/build-all.sh
    sed -i.bak 's#scripts/build.sh#scripts/build-all.sh#' Makefile && rm Makefile.bak
    git commit -qam "rename build script"
    git log --oneline -1 ;;
  *) echo "unknown step: $step" >&2; exit 2 ;;
esac
