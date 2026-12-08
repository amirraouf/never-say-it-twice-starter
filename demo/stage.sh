#!/usr/bin/env bash
# demo/stage.sh <step> [folder]: the between-scene changes, so each takes one short command on camera.
# Folder: the demo project; by default the current folder (run it from the right pane, in the project).
#   tag        the redesign ships: commit web/redesign/ and tag v2.0.0 (scene 4)
#   teammate   a teammate adds a test tip to CLAUDE.md by hand (scene 5)
#   rename     scripts/build.sh is renamed to scripts/build-all.sh (optional stale-rule scene)
#   quiet      an old rule scoped to web/legacy/** that nobody has touched since: kept the way /nsit:learn
#              keeps one, then 9 sessions start without it coming up (the real SessionStart hook, run 9
#              times), so the next real session is the 10th (extras scene E3)
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
step="${1:?usage: demo/stage.sh tag|teammate|rename|quiet [folder]}"
cd "${2:-$PWD}"
if [ ! -f Makefile ] || [ ! -d api ] || [ ! -d .git ]; then
  echo "$PWD is not a demo project (from demo/setup.sh). Run this inside one, or pass its folder." >&2
  exit 1
fi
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
  quiet)
    nsit=(python3 "$repo/solution/bin/nsit" --project "$PWD")
    "${nsit[@]}" retire --id legacy-css --reason "demo: staged again" >/dev/null 2>&1 || true
    "${nsit[@]}" add --id legacy-css --text "Keep web/legacy styles in legacy.css, never inline" \
      --who "Lena (teammate)" --when 2026-09-14 --why "the old theme overrode inline styles" \
      --paths "web/legacy/**" >/dev/null
    for i in 1 2 3 4 5 6 7 8 9; do
      echo "{\"session_id\": \"demo-quiet-$$-$i\", \"source\": \"startup\"}" | "${nsit[@]}" hook SessionStart >/dev/null
    done
    echo "legacy-css kept; 9 sessions since without it coming up" ;;
  *) echo "unknown step: $step" >&2; exit 2 ;;
esac
