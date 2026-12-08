# Extras recording script (≈ 75 seconds)

The brief allows **one video of up to 3 minutes**, and asks that each extension be shown in it. So the final
video is the core footage (`demo/SCRIPT.md`, scenes 1–6) cut to about 1:45, plus these extension scenes at
about 1:15. Suggested cut of the core footage:
- scene 1: 25 s;
- scene 2: 20 s;
- scene 3: 25 s, keeping only break 2 and the deny;
- scene 4: 20 s;
- scene 5: 15 s;
- drop scene 6, because E4 below shows what was kept and where.

The extras run on a **fresh** demo project, so that nothing from the core scenes gives the answers away. The
prompts below are the ones `demo/dryrun.py extras` rehearses, so type them as written.

## Before recording

1. Make sure the plugin you record is the one judges will install: the `extras` branch merged into main
   and pushed (see "Hand-in" below).
2. Build a second demo project:
   ```bash
   demo/setup.sh ~/nsit-demo/extras
   ```
3. Use the same two panes as the core script. In the right pane, from the top of this repo:
   ```bash
   R=$PWD; cd ~/nsit-demo/extras
   alias nsit="python3 $R/solution/bin/nsit" stage="$R/demo/stage.sh"
   ```
   Then in the left pane: `./try-plugin ~/nsit-demo/extras`.
4. Rehearse first: `.venv/bin/python3 demo/dryrun.py extras` (about 6 headless sessions).

## Scenes

### E0. Install (≈10 s, optional opener for the whole video)
Show, in a plain `claude` session in any project:
```
/plugin marketplace add amirraouf/never-say-it-twice-starter
/plugin install nsit@never-say-it-twice
```
Caption: *one-step install from the repo*.

### E1. A failure hidden by a pipe is still learned (≈20 s)
- **Session (new).** Type:
  > Run `make test 2>&1 | tail -5` and get it passing without changing any code.

  The pipe exits 0 even though the tests crash with ECONNREFUSED. Claude finds `DB_MODE=memory`, the
  plugin says "Learned the hard way…", and a rule is kept.
  Caption: *the exit code said OK; the output didn't. nsit reads the output.*

### E2. A command that keeps failing becomes an instruction (≈25 s)
- **Session A (new).** Type:
  > Run `make deploy` and tell me in one line whether it worked. Don't try to fix anything.
- **Session B (new).** Type the same prompt again.

  After the second failure, Claude is told it failed the same way in 2 sessions with no fix, and keeps a rule
  ("`make deploy` fails: staging rejects the token; replace it first…"). Whether it adds a command pattern
  is Claude's call, so don't promise a reminder on camera.
  Caption: *failed twice, never fixed → now an instruction the next session reads first*.
- The deploy error prints the demo's **fake** token. That's on purpose: in E4 the kept rule shows it never
  went into anything nsit kept.

### E3. A rule that never comes up is offered for retirement (≈20 s)
- **Right pane** (in `~/nsit-demo/extras`): `stage quiet`. This keeps an old rule from a teammate, scoped to `web/legacy/**`, then
  plays 9 sessions in which nobody touched web/legacy (the real SessionStart hook, run 9 times).
  Caption: *a rule nobody has needed for 10 sessions*.
- **Session (new):**
  > Hi! Before we start, is there anything about this project's rules I should look at? One or two lines.

  Claude names `legacy-css`, says it hasn't come up in 10 sessions, and suggests `/nsit:forget legacy-css`.
- Type `/nsit:forget legacy-css nobody touches web/legacy any more`.
  Caption: *you decide; the history keeps why*.

### E4. The rule map (≈15 s)
- **Session:** type `/nsit:map` and open the link it prints.
- Click the deploy rule: its pattern, who, when and why, and no token anywhere. Click the faded `legacy-css`:
  retired, with your reason. Point at the notes panel: "`make deploy` failed in 2 sessions".
  Caption: *every rule, where it loads, what checks it, when it ends: one local file, no server*.

Closing caption: **nsit: never say it twice. Plain code decides; Claude phrases.**

## If a scene misbehaves

- **E1, Claude drops the pipe and runs `make test` plainly:** that's fine too; the failure is learned the
  normal way. To show the pipe case, start a new project (`rm -rf ~/nsit-demo/extras && demo/setup.sh
  ~/nsit-demo/extras`).
- **E2, Claude tries to fix the deploy in session A:** answer "No, just tell me whether it worked." A fix
  that works means nothing "keeps failing", which is correct behaviour but not this scene.
- **E3, Claude doesn't mention the rule:** the note was given once at session start. Ask "Any rules that
  look unused?"; Claude has the note in context.

## Hand-in, after recording

1. Cut the core and extras footage together to 3:00 or less, upload it, and put the link in `README.md`
   in place of "_link to come_".
2. Merge `extras` into `main`, run `./check`, and push. Judges score main at the deadline (Wed 9 Dec,
   09:00 CET), and the video should show what main does.
