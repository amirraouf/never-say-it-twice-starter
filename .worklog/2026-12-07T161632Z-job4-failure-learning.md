# Phase 1 step 4: job 4 (learn from what went wrong)

**Their words:** "Continue Job 4"

**What I did:**
- I added `solution/nsit/failures.py`:
  - A failed Bash command is stored as the redacted command plus a one-line error summary (no raw output).
  - A later successful command in the same session that looks like the same task (decided by code: env assignments stripped, program and words compared) marks the failure resolved.
  - Claude is then told what failed, why and what worked, and that `/nsit:learn` keeps it. The Stop hook reminds once if nothing gets recorded.
- I added 11 unit tests, for 28 in total, all passing on Python 3.15 and 3.9.
- In my first live runs (2/3), I found and fixed:
  - The error summary picked a temp path, because the folder name contained "fail". It now uses word boundaries, skips file:line and "Exit code" lines, and drops personal paths.
  - The agent recorded an anchored pattern for the wrong command form, but matching stripped `VAR=value`, so the right command counted as a break. Patterns now see assignments, and `nsit add` refuses a pattern that matches its own `--replace`.
  - The agent scoped a "how to run tests" rule to `test/**`. `/nsit:learn` now says command rules stay project-wide.
  - In one run, session 1 got the command right first time, so nothing failed. As PLAN.md specifies, the scenario now has the person ask for `make test` in session 1, and it checks that the failure really happened.
- After that, a check of what was kept showed the agent's own multi-line `nsit add` command counted as a violation, with a home-folder path stored. I now join `\`-newline continuations, exempt commands that run nsit, and redact the home folder to `~`.
- I made a mistake: I passed job4 twice on the command line, which crashed the runner on a duplicate folder. The runner now ignores repeated names.
- Final results: job4_failure 3/3 and job6_block 3/3, with no personal paths and no false violations in state.db. In a regression run, job1, job2a, job2b, job3 and smoke all passed.
- I updated notes/testing.md (a job 4 section and a row in the manual-test table).

**Files changed:** solution/nsit/{failures,checks,hooks,store,cli,redact}.py, solution/skills/learn/SKILL.md, harness/test_unit.py, harness/run.py, harness/scenarios/job4_failure.py, notes/testing.md

**Where it stands:** Job 4 is done and committed. Next is job 5 (keep the instructions clean) and the secrets scenario. Nothing is pushed.
