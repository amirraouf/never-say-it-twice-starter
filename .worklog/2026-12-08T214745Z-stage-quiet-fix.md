# Fix: `stage quiet` acted on the wrong project

**Their words:** "stage quiet didn't run properly" (they had also run `/autocompact keep all`, a Claude Code command, not a request to me)

**What I did:**
- I reproduced it. With no folder given, `demo/stage.sh` always used `~/nsit-demo/todo-service`, so `stage quiet` run inside `~/nsit-demo/extras` changed the core demo project. On their second try it stopped with "rule legacy-css exists". The rehearsal passed only because it always passes the folder.
- Fix 1: `stage.sh` now acts on the current folder by default, and refuses a folder that isn't a demo project. `quiet` retires an earlier `legacy-css` first, and uses unique session ids per run.
- Testing a rerun found a plugin bug: timestamps were whole seconds, so a rule re-added within the same second counted earlier sessions, and the idle report fired during staging and was swallowed. Fix 2: the store keeps microseconds (the map shows times to the second), and "already reported" is judged by event order, not by timestamp. I added a unit test for the rerun case (45 tests, passing on 3.15 and 3.9).
- Checks: ext_idle, ext_keeps_failing, job1, job4, job6 and map each pass 1/1; `demo/dryrun.py extras` runs 4/4 scenes with 0 problems.
- Their `~/nsit-demo/todo-service` still holds the `legacy-css` rule and 9 staged sessions from the run that went to the wrong project. I left it alone and told them.

**Files changed:** demo/stage.sh, demo/SCRIPT-extras.md, solution/nsit/store.py, solution/nsit/usage.py, solution/nsit/graph.py, harness/test_unit.py

**Where it stands:** Fixed and committed on `extras`, not pushed. They can run `stage quiet` in `~/nsit-demo/extras` now. The merge into main and the push still wait for their OK.
