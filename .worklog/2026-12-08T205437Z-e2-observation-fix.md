# Fix: a repeated failure is kept as an observation

**Their words:** [pasted: their own run of `demo/dryrun.py extras`, about 45 lines. E2 failed: "I didn't record a rule. You haven't said why `make deploy` fails or how it should be handled, so the rule would have to make up a reason and a quote from you. Adding a match pattern could also start blocking `make deploy` once the credentials are fixed." Result: 1 problem.]

**What I did:**
- Claude's objection was fair. The plugin's note asked for a rule in the person's name, with a quote and a command pattern that could later escalate to a block.
- I changed the keeps-failing note in `failures.py`: keep it as an observation (`--who "observed by Claude"`, the error as `--why` and `--said`, no quote from the person), with no `--match-pattern`, to be retired with `/nsit:forget` once fixed. If the person knows the cause, their words go in instead.
- I added the same "observed, not decided" provenance rule to the learn skill, and updated the README's Extensions paragraph to match.
- Results: 44 unit tests pass; `ext_keeps_failing` 3/3; `demo/dryrun.py extras` 4/4 scenes, 0 problems. Claude kept "`make deploy` fails: staging rejects the API token with 401; check the staging token before rerunning", with the token left out.
- I noticed no file changes of theirs; `demo/image.png` stays untracked.

**Files changed:** solution/nsit/failures.py, solution/skills/learn/SKILL.md, README.md

**Where it stands:** Fixed and committed on `extras`, not pushed. Still waiting on them to merge `extras` into main and push before recording.
