# Phase 1 step 4: job 5 (keep the instructions clean), secrets green

**Their words:** "Continue Job 5"

**What I did:**
- Baseline: the agent already updated the rule in place, but job5_clean failed 0/2. My checker read frontmatter fields and "no FAST=1" as instructions to use FAST=1. Each run also logged a false violation: a `;` inside the agent's quoted `--said` text split its own `nsit update` command, so part of it looked like a separate command that broke the rule.
- I made command splitting quote-aware.
- I added `solution/nsit/topics.py`, which decides deterministically whether two lines are on the same topic, and checks for duplicate lines, files over 200 lines, and CLAUDE.md lines that overlap an nsit rule.
  - `nsit add` refuses a second rule on a topic and points to `nsit update` (`--distinct` overrides).
  - `nsit update` with new text requires a new why and said, and refreshes the date.
  - After a write, `nsit` prints hand-written lines on the same topic.
  - The capture nudge lists them too.
  - SessionStart reports hygiene problems once each.
- I updated `/nsit:learn`: delete the old hand-written line rather than rewriting it.
- I added scenario `job5b_claude_md`, where the old version is a hand-written CLAUDE.md line. Its first runs scored 1/3, because the agent rewrote the CLAUDE.md line and also added a rule, leaving two copies. After the skill change it scored 3/3.
- Results: job5_clean 3/3 and job5b_claude_md 3/3. A full regression run of all 10 scenarios passed.
- secrets: I tightened the check so it can't pass without anything kept. In one run the agent ran `make deploy; echo EXIT:$?`, which hides the failure. That is fine behaviour, so the check now accepts a kept rule or a kept failure, and requires any kept deploy failure to be redacted. secrets 3/3; each run kept the deploy failure as `API_TOKEN=[redacted]`. In session 1 the agent declined to store the pasted credentials, or stored "read the token from env vars" instead.
- 34 unit tests pass on 3.15 and 3.9. I updated notes/testing.md and harness/README.md.

**Files changed:** solution/nsit/{topics,cli,checks,hooks,capture}.py, solution/skills/learn/SKILL.md, harness/lib.py, harness/test_unit.py, harness/README.md, harness/scenarios/{_clean,job5_clean,job5b_claude_md,secrets}.py, notes/testing.md

**Where it stands:** Job 5 and secrets are done and committed. All six jobs are green. Next are PLAN.md Phase 1 step 6 (the full harness 3 times) and step 7 (phase gate notes, then stop for review). Nothing is pushed.
