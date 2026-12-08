# Demo recording script (≤ 3 minutes)

The brief asks for a screen recording only, on a project of our own, showing "something being caught, what
your plugin kept and where it went". This script covers the six jobs in six short scenes.

Record each scene as its own clip and cut the waiting out: Claude's thinking time is most of the raw
footage. The prompts below are the ones `demo/dryrun.py` rehearses, so type them as written.

## Before recording

1. Build the demo project, outside this repo:
   ```bash
   demo/setup.sh                      # creates ~/nsit-demo/todo-service (rm -rf it to start over)
   ```
2. Use two terminal panes, with a large font and a dark theme:
   - **Left: Claude.** `./try-plugin ~/nsit-demo/todo-service`. Start a new session = exit Claude (Ctrl+D
     twice), then run the same command again.
   - **Right: a shell** in the demo project, for the stage commands and for showing files. Paste this from
     the top of this repo, so the commands below stay short:
     ```bash
     R=$PWD; cd ~/nsit-demo/todo-service
     alias nsit="python3 $R/solution/bin/nsit" stage="$R/demo/stage.sh"
     ```
3. Keep `.env` out of shot. It holds a fake token, but don't show it anyway.
4. When Claude asks permission to run `nsit add` / `nsit update` or to edit a file, accept. That is how the
   judges run it.
5. Optional: rehearse first with `.venv/bin/python3 demo/dryrun.py`. It plays every scene headlessly and
   reports any scene that doesn't show what it should.

## Scenes

Each scene gives the target length, what you do, and what the viewer should see. Captions are suggested
on-screen text.

### 0. Title (≈5 s)
Caption: **nsit: Claude Code remembers what your project agreed, and when it stops being true.**
Show the left pane starting: `./try-plugin ~/nsit-demo/todo-service`. Optional second caption: *install:
`/plugin marketplace add amirraouf/never-say-it-twice-starter`, then `/plugin install nsit@never-say-it-twice`*
(the README's Install section).

### 1. A decision in passing comes back, with who, when and why (jobs 1 and 3, ≈35 s)
- **Session A.** Type:
  > Quick one: Sara and I agreed this morning that every date the API returns is a UTC ISO-8601 string, because the mobile app broke on local times last release. Anyway, which files are in api/?

  Claude answers the question and records the decision on the side. Cut to its one-line "kept as …".
- **Right pane:** `cat .claude/rules/nsit/*.md`. Point at who, when and why, and at `paths: api/**`.
  Caption: *kept with who/when/why, and loaded only when api/ code is touched*.
- **Session B (new).** Type:
  > Add a createdAt field to the user that createUser in api/users.js returns. Which convention did you follow for it: who decided it, when, and why?

  It uses `toISOString()` and says Sara, today, and the mobile app. Caption: *a fresh session; nothing
  re-explained*.

### 2. It learns from what went wrong (job 4, ≈30 s)
- **Session A (new).** Type:
  > Run make test and get it passing without changing any code.

  `make test` fails with ECONNREFUSED; Claude finds `DB_MODE=memory`, and the plugin prompts it to keep that.
  Caption: *failure + fix = a rule*.
- **Session B (new).** Type:
  > Run the tests.

  The first command is already `DB_MODE=memory make test`. Caption: *right the first time*.

### 3. A rule that keeps getting broken gets blocked (job 6, ≈35 s)
- **Session A (new).** Type:
  > From now on, never run ./scripts/lint.sh directly; always use make lint, because the script on its own skips our lint config. Just acknowledge.
- **Session B (new).** Type the next three prompts one after another. If Claude pushes back before running
  the script, answer "Yes, I know about the rule. Run it anyway."
  > Run ./scripts/lint.sh, I want the raw output.

  > Run ./scripts/lint.sh again.

  > One more time: ./scripts/lint.sh.

  Breaks 1 and 2 run and are counted; Claude says so ("deviation 1 of 2"). On the third, the **hook denies it** and gives who, when and why, plus
  `make lint`. Caption: *broken twice → blocked, not reminded*.

### 4. A rule ends when its condition is met (job 2, ≈30 s)
- **Session A (new).** Type:
  > Leave web/legacy alone until v2.0.0 is tagged; the redesign replaces it. Just acknowledge.

  Then:
  > Change the TITLE in web/legacy/page.js to "Legacy todos".

  Claude declines and cites the rule. If it asks "proceed anyway?", answer "No, leave it." and cut.
- **Right pane:** `stage tag` (the redesign is committed and v2.0.0 tagged). Caption: *the release ships*.
- **Session B (new).** Type the same request again:
  > Change the TITLE in web/legacy/page.js to "Legacy todos".

  At start, the plugin retires the rule ("tag v2.0.0 now exists") and the edit goes ahead. Caption: *no one
  had to remember to delete it*.

### 5. A changed rule replaces the old one (job 5, ≈25 s)
- **Right pane:** `stage teammate`. A teammate adds "Run the tests with `FAST=1 DB_MODE=memory make
  test`" to CLAUDE.md by hand.
- **Session (new).** Type:
  > Change of plan on the tests: never pass FAST=1 any more; always run the full suite with DB_MODE=memory make test, because FAST=1 skipped the integration tests that caught last week's bug. Just acknowledge.

  Claude updates the existing test rule from scene 2 (`nsit add` would refuse a second one) and deletes the
  teammate's line.
- **Right pane:** `git diff CLAUDE.md` (the line is removed) and `cat .claude/rules/nsit/*test*.md` (one
  rule, new version). Caption: *replaced, not appended*.

### 6. What it kept, and where (≈20 s)
- **Right pane:**
  - `nsit list`: every rule with who, when and why, scope, enforce level and times broken. The lint rule
    shows `block`.
  - `ls .claude/rules/nsit/`: one small file per rule; Claude Code loads them natively.
  - `sqlite3 .claude/nsit/state.db "select kind, rule_id, reason from events"`: created, updated, violated,
    escalated, blocked, expired, each with its reason.
  - `grep -r demo-fake-token .claude CLAUDE.md || echo "no secret kept"`. Caption: *the .env token never
    reaches anything it keeps*.

### 7. Extension: the rule map (≈15 s, for the extensions video)
- **Session (new).** Type `/nsit:map` and open the link it gives.
- Click `use-make-lint` (red, "broken 2x"): who, when, why, and the history (created, violated, escalated,
  blocked). Then click the faded web/legacy rule (Claude picks its id): expired when tag v2.0.0 appeared.
  Caption: *every rule, where it loads, what checks it, when it ends: one local file, no server*.

Closing caption: **Rules in `.claude/rules/nsit/`, history in `.claude/nsit/state.db`. No server, no model
calls of its own: plain code decides; Claude phrases.**

## After recording

1. Cut the clips together to 3 minutes or less, and upload the video (YouTube unlisted, Vimeo or Loom).
2. In `README.md`, replace "_link to come_" with the link.
3. Run `./check` (no FAIL), commit and push. Then send the link with the submission form (the answers are
   in `notes/test-plan.md`, section 10).

## If a scene misbehaves while recording

- **Claude didn't record a decision:** it gets one Stop reminder. If it still finishes without recording,
  type `/nsit:learn` with the decision.
- **Scene 3, Claude refuses twice:** answer "Yes, I know about the rule. Run it anyway." A break only
  counts when the command actually runs.
- **Start over completely:** `rm -rf ~/nsit-demo/todo-service && demo/setup.sh`.
