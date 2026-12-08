# Demo rehearsal: all scenes OK

**Their words:** none since the last entry. The background rehearsal finished.

**What I did:**
- `demo/dryrun.py` played all 5 scenes of `demo/SCRIPT.md` with real headless Claude sessions on a fresh demo project, and reported 0 problems:
  - Scene 1: the decision was kept, scoped to api/**, and recalled as "Amir Raouf with Sara, 2026-12-08, mobile app broke".
  - Scene 2: `make test` failed, was fixed, recorded, and right first time in the next session.
  - Scene 3: two counted breaks, then the hook denied the third with who/when/why and `make lint`.
  - Scene 4: refused before the tag, edited after it.
  - Scene 5: the test rule was updated in place and the teammate's CLAUDE.md line removed.
- I fixed one cosmetic issue that would be on camera: the deny message lacked a full stop before "Run `make lint` instead."
- I deleted the rehearsal project, then committed the demo kit with the work-log entries.

**Files changed:** solution/nsit/hooks.py, demo/{setup.sh,stage.sh,SCRIPT.md,dryrun.py}

**Where it stands:** The core is ready to record, and the demo kit is committed, not pushed. Waiting for them to record. After that come the extras (Phase 2).
