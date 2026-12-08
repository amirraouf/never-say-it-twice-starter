---
disable-model-invocation: true
description: Draw the project's rule map, a single HTML page showing each rule, where it loads, what checks it, when it ends, and its history.
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/bin/nsit" map`. It writes one self-contained HTML file to
`.claude/nsit/map.html` and prints its `file://` link. It starts no server, and the page loads nothing from the
network.

Give the person the link and say in one line what the map shows (active rules, blocking ones, retired ones). On
macOS, offer to open it with `open .claude/nsit/map.html`. Don't open it unless they say yes.
