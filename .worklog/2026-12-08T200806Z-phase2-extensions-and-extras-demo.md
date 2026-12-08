# Phase 2 extensions and the extras demo kit

**Their words:** "I want to record a demo how it's working once 2nd and 3rd phase"

**What I did:**
- I took it to mean: finish Phase 2 and Phase 3, then prepare a recording kit. I worked on the `extras` branch throughout.
- Extension "retire instructions that never matter" (from the brief):
  - a new `usage.py`, a `sessions` and `hits` table, and a new InstructionsLoaded hook;
  - a rule comes up when its command is matched or Claude Code loads its scoped file;
  - after 10 quiet sessions Claude mentions it once and suggests `/nsit:forget`;
  - rules that load every session can't be measured and are never flagged;
  - no state is written in projects without nsit rules.
- Extension "turn a command that keeps failing into an instruction" (from the brief): the same command failing the same way in 2 sessions, never fixed, makes Claude keep what is known. It asks once per command, and not when a rule already covers it. The Stop reminder covers it too.
- The map now shows how often each rule came up, flags quiet rules, and lists commands that keep failing.
- Tests:
  - 5 new unit tests (44 in total) pass on 3.15 and 3.9;
  - the new scenarios `ext_idle` and `ext_keeps_failing` passed 3/3 (2 runs, plus 1 in the full run);
  - a full suite run passed all 13 scenarios.
- I checked what Claude actually kept (for example, "`make deploy` fails: staging rejects the token…") and the idle answer naming `/nsit:forget legacy-css`.
- I wrote `demo/SCRIPT-extras.md`:
  - E0 install, E1 pipe failure, E2 keeps failing, E3 quiet rule plus `/nsit:forget`, E4 map;
  - how to cut the core footage so the single video stays at 3 minutes or less.
- I added `stage quiet` to `demo/stage.sh`, and `demo/dryrun.py extras`. The rehearsal ran 4/4 scenes with 0 problems.
- One fix from it: Claude kept the deploy rule without a command pattern, so the script and README no longer promise a reminder.
- I fixed a broken README table row (a line break inside the job 4 cell), and added an Extensions section, the hooks table and the test count. The test plan gains X4–X6. I wrote `notes/phase2-status.md`.
- Not built: Graph UI v2 (it would need a server, which breaks "no network"), org rules (time; little effect in the final round), and backing a rule with a check.

**Files changed:** solution/nsit/{usage.py (new), store.py, hooks.py, failures.py, graph.py}, solution/hooks/hooks.json, harness/test_unit.py, harness/scenarios/{ext_idle.py, ext_keeps_failing.py} (new), demo/{SCRIPT-extras.md (new), stage.sh, dryrun.py}, README.md, notes/test-plan.md, notes/phase2-status.md (new)

**Where it stands:** Phase 2 is done as far as it goes, and the kit is ready to record. Waiting on them: merge `extras` into main and push (the video should show what main does). Nothing is pushed.
