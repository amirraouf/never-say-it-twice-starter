# Phase 2 step 1: rule map, plus failures hidden by a pipe

**Their words:** "Continue on phase 2"

**What I did:**
- I built Graph UI v1 (PLAN.md Phase 2, step 1):
  - `nsit map` / `/nsit:map` (user-only) writes one self-contained HTML file, `.claude/nsit/map.html`. It starts no server, uses no CDN and has no external links. I chose a file over a local server so the README's "no sockets" claim holds.
  - The graph has four columns: where a rule loads → the rule → its command check → its end condition. Retired and expired rules are rebuilt from their history and drawn faded.
  - Clicking a rule shows who, when, why, the person's words, the file, times broken and the full history; `#rule-id` opens a rule.
  - Everything is redacted again before writing, and `<` is escaped so rule text can't break out of the page's script.
  - It handles light and dark mode and phone width; I checked all three in headless Chrome screenshots.
- I added 2 unit tests and a live harness scenario `map` (passed).
- The full regression run then failed job3 and job4. I looked at the transcripts:
  - **job4 (a real gap):** Claude ran `make test 2>&1 | tail -40`. The pipe exits 0, so the failure was never seen and nothing was learned. I added `failures.hidden_failure`: for a piped command whose output clearly shows an error (ECONNREFUSED-style codes, `Error:`, `npm ERR!`, `make: ***`, a traceback, "N failed"), it records the one non-viewer command as failed. It blames nothing if only viewers ran or more than one command could have failed. I added 2 unit tests. I also updated the scenario precondition to accept a failure that only shows in the output. job4 is now 3/3.
  - **job3 (the model, not the plugin):** In the web/ session Claude itself ran `ls .claude` and `cat` on the rule file. I tested without the new map skill and still got 2/3, so the map wasn't the cause. Committing the seeded rule made it worse (0/3), so I reverted that. The check now only fails if the rule text reaches the session before Claude's own first command touching `.claude/`. Replaying the 3 earlier failing transcripts: they pass, and an injected copy is still caught. job3 is now 3/3.
- Full suite once after the fixes: 11/11 scenarios pass. 39 unit tests pass on 3.15 and 3.9.
- I updated the README (map section, map.html in the "writes" table, the pipe case in job 4), the test plan (X1–X3, J4.6, D6) and the demo script (scene 7: the map).
- I left their own `.gitignore` change (`**.mp4`) uncommitted.

**Files changed:** solution/nsit/graph.py (new), solution/nsit/cli.py, solution/nsit/failures.py, solution/nsit/hooks.py, solution/skills/map/SKILL.md (new), harness/test_unit.py, harness/scenarios/map.py (new), harness/scenarios/job3_scope.py, harness/scenarios/job4_failure.py, README.md, notes/test-plan.md, demo/SCRIPT.md

**Where it stands:** Step 1 is done and committed, not pushed. Next in PLAN.md: the global index and org rules.
