# Phase 1 step 1: eval harness

**Their words:** none since the last entry. This continues the same request.

**What I did:**
- I built `harness/`: `run.sh` and `run.py` (parallel runs, PASS/FAIL per scenario and run, a summary), `lib.py` (fixture, headless `claude -p` sessions, parsing of the stream-json output, state.db and hook-log helpers), and nine scenarios: smoke, the six jobs (2a and 2b separate), and secrets.
- I built a synthetic fixture, a small todo service with api/, web/, a Makefile, scripts and Node tests. Its harness-only logging hook records `InstructionsLoaded`, tool events and transcripts.
- My first full run showed that job4's fixture was too fake. The agent saw that the test script only echoed, and decided there were no tests. I replaced it with a real Node test runner that fails with ECONNREFUSED unless `DB_MODE=memory` is set.
- Results: smoke PASS. It also showed that a failing Bash fires `PostToolUseFailure`, which I added to notes/plan-deltas.md. Every job scenario FAILs as expected, because the plugin is still a stub. Jobs 2a, 2b, 3 and 6 fail at setup because `nsit add` doesn't exist yet. Job 4 now fails for the right reason: session 2 repeated plain `make test`.
- Your global git ignore drops `**/.claude/settings.local.json`, so I store the fixture's copy as `claude-settings.local.json` and put it in place when the fixture is built.
- I left the untracked `nsit-plugin-flow.svg` at the top of the repo alone. I didn't create it.

**Files changed:** .gitignore, harness/ (README.md, run.sh, run.py, lib.py, scenarios/*.py, fixture/**), notes/plan-deltas.md

**Where it stands:** Phase 1 step 1 done and committed. Next is Phase 1 step 2 (job 6, then job 2). Nothing is pushed yet.
