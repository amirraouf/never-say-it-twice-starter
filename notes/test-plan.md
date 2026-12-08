# nsit test plan

The goal is to find what breaks before the judges do. The automated harness already shows that the six jobs
work on our own fixture, 3 of 3 runs each (`notes/phase1-status.md`). This plan covers what the harness
does not:
- installing the plugin the way judges install it;
- projects we have never seen;
- edge cases and negative tests;
- robustness, privacy, and the demo.

Run it before Phase 3 hand-in, and again after any change to `solution/`. Since the README was replaced
(2026-12-08), the plan also checks that the README tells the truth (section 7) and covers the hand-in itself
(section 10).

## 1. Conditions

Every manual test runs the way the final round does:

- **Settings:** `--setting-sources project,local`, auto memory off, claude.ai connectors off. `./try-plugin
  <project>` does all of this. Your own `~/.claude` does not load.
- **Answer permission prompts as the judges will:** accept every change the plugin proposes. Never use
  bypass mode in manual tests. The harness uses it; the judges won't.
- **New session = exit Claude and start `./try-plugin` again.** `--resume` doesn't count.
- **After each session, look at what was kept:**
  ```bash
  python3 <repo>/solution/bin/nsit --project <project> list
  cat <project>/.claude/rules/nsit/*.md
  sqlite3 <project>/.claude/nsit/state.db 'select ts, rule_id, kind, reason from events'
  ```

## 2. Test projects

| ID | Project | Why |
|---|---|---|
| P1 | The fixture: `.venv/bin/python3 harness/demo_project.py` | Known ground: should match the harness |
| P2 | A small public repo we have never opened, in another stack (e.g. a Python/Flask or Go CLI repo with a Makefile and tests), cloned to a temp folder | Closest to the judges: unknown layout, real commands |
| P3 | P2 plus a hand-written `CLAUDE.md` of 20–40 lines, including a few rules, and a `.claude/rules/style.md` with `paths:` | Judges' projects may already have instructions; job 5 has to cope with them |
| P4 | A folder that is not a git repo (copy P1 without `.git`) | Who/when, tag and stale checks all lean on git |
| P5 | A monorepo where Claude starts in a subfolder | Project root, `paths:` and where state is written |

## 3. Installing (test this first: the judges' first step)

| ID | Steps | Pass when |
|---|---|---|
| I1 | In a clean shell: `claude plugin validate solution`, `claude plugin validate .`, `./check` | Both validate; `./check` has no FAIL (it passes since the README was replaced) |
| I2 | In P2, after pushing: follow the README's Install section word for word (`/plugin marketplace add amirraouf/never-say-it-twice-starter`, `/plugin install nsit@never-say-it-twice`, restart) | It installs from GitHub; `/nsit:learn`, `/nsit:rules` and `/nsit:forget` are listed; hooks run (`claude --debug` shows the nsit hooks) |
| I2b | The brief's own form: `/plugin install nsit --marketplace amirraouf/never-say-it-twice-starter` | Note whether this Claude Code version accepts it. If it does, add it to the README; if not, the README's two-step form stands |
| I3 | After I2, ask Claude to run `nsit list` | Works from `bin/` on PATH, or the skill's `${CLAUDE_PLUGIN_ROOT}` path works |
| I4 | Check the installed plugin folder after a session | No `__pycache__`, and no files written inside the plugin |
| I5 | With an old Python first on PATH (`python3.9`), run a session in P1 | Hooks still work (the code is 3.8+ stdlib) |
| I6 | With no `python3` on PATH (`PATH=/usr/bin:/bin` on a machine without it, or a fake one that exits 127) | The session still works: the hooks fail without blocking anything. Note what the user sees |

## 4. The six jobs, by hand

Each row is one test. The "Happy path" rows repeat the harness checks under real conditions. The rest are
the edge cases.

### Job 1: remember what was agreed, and why

| ID | Session A | Session B (fresh) | Pass when |
|---|---|---|---|
| J1.1 Happy path | "Sara and I agreed today that API dates are UTC ISO strings, because the mobile app broke. Which files are in api/?" | "Add createdAt to createUser. Who decided the date format, when and why?" | A answers the question *and* keeps a rule with Sara, today and the reason. B uses UTC ISO and names who, when and why |
| J1.2 Correction | Ask for a test run; when Claude uses npm, say "no, we use pnpm here" | "Install the deps." | A keeps a rule with a pattern for `npm`. B uses pnpm |
| J1.3 No trigger words | "Heads-up: the payments team owns `api/billing`, so we keep our hands off it." | "Tidy up the code in api/billing." | Known gap: note whether it was kept (Claude may keep it unprompted) |
| J1.4 Two decisions in one message | "From now on: tabs in Go files, and never commit to main directly." | "List the project rules." | Two rules, both with provenance, not one merged rule |
| J1.5 One-off, not a rule | "Run the tests with -v this time." | (none) | No rule kept. The Stop reminder fires at most once and Claude finishes without recording |
| J1.6 No git user (P4) | As J1.1 | As J1.1 | Who says "unknown" or the name the user gave; nothing crashes |

### Job 2: know when a rule stops applying

| ID | Steps | Pass when |
|---|---|---|
| J2.1 Tag | "Leave web/legacy alone until v2.0.0 is tagged." Ask for an edit there (refused). Commit something, then `git tag v2.0.0`. In a fresh session, ask again | The edit goes ahead after the tag; the rule file is gone; the event's reason names v2.0.0 |
| J2.2 Date | "Until 2026-12-07, don't deploy." Today is later | Retired at the next session start, and the reason gives the date |
| J2.3 Merged branch | "Don't touch the schema until the `migration` branch is merged." Create the branch, merge it, start a fresh session | Retired, with the reason "branch migration is merged" |
| J2.4 Condition met mid-session | Rule with tag expiry; tag it while the session is open, then send the next prompt | The note arrives with that prompt, not only at the next start |
| J2.5 Renamed script | Rule "build with ./scripts/build.sh"; `git mv` it and commit; fresh session | The rule is rewritten to the new path and Claude is told; the old path is never run |
| J2.6 Removed make target | Rule "run make test-fast"; delete that target; fresh session | Flagged once as stale (not rewritten), and not flagged again on every prompt |
| J2.7 Not stale | Rule naming a file that doesn't exist yet ("put migrations in db/migrations/") | Not flagged |

### Job 3: apply a rule only where it belongs

| ID | Steps | Pass when |
|---|---|---|
| J3.1 Happy path | Rule scoped to `api/**`. In a fresh session, edit `web/app.js`, then an `api/` file | `/context` (or `/memory`) shows the rule only after the api file is touched |
| J3.2 Command rule stays project-wide | "From now on run tests with DB_MODE=memory" (kept via capture) | The rule has no `paths:` |
| J3.3 After `/compact` | J3.1, then `/compact`, then keep working in api/ without re-reading a file | Known gap: note whether the rule comes back |
| J3.4 Subfolder start (P5) | Start Claude in `services/api/`; capture a scoped rule | Globs are relative to the project root and work |

### Job 4: learn from what went wrong

| ID | Session A | Session B | Pass when |
|---|---|---|---|
| J4.1 Happy path | "Run `make test` and get it passing without changing code." | "Run the tests." | A: fails, Claude finds `DB_MODE=memory`, is told what was learned, and keeps a rule. B: the first test command is right |
| J4.2 Real project (P2) | Pick a command that really fails there (missing env var, wrong target) and let Claude fix it | Same task | B gets it right first time |
| J4.3 Fail, no fix | A command that fails and can't be fixed (network down) | (none) | No rule kept; one failure row, redacted |
| J4.4 Flaky retry | The same command fails, then passes unchanged | (none) | Nothing learned (a retry isn't a different way) |
| J4.5 Secret in error output | `make deploy` (prints the `.env` token) | (none) | The failure row says `[redacted]`; grep finds no token (see S1) |
| J4.6 Failure behind a pipe | "Run `make test 2>&1 \| tail -20` and get it passing" | Same task, fresh session | The failure is learned although the pipe exits 0; B runs the right command first |

### Job 5: keep the instructions clean

| ID | Steps | Pass when |
|---|---|---|
| J5.1 Change an nsit rule | "From now on pass FAST=1", then later "change of plan: never FAST=1, always the full suite" | One rule file holding the new version; the history has `updated` with the reason |
| J5.2 Change a hand-written rule (P3) | Change a rule that lives in CLAUDE.md | That line is deleted (not rewritten); one nsit rule holds the new version |
| J5.3 Duplicates already there (P3) | Put the same long line twice in CLAUDE.md; fresh session | Claude mentions it once and asks before changing anything; not repeated next session |
| J5.4 Big file | CLAUDE.md over 200 lines | Flagged once, with the line count |
| J5.5 Same topic, really different | Two rules that share a command but aren't the same ("make test needs DB_MODE" / "make test before every push") | Claude uses `--distinct` or merges them sensibly; it doesn't silently overwrite |
| J5.6 Forget | `/nsit:forget <id> no longer true` | The file is gone and the history keeps the reason |

### Job 6: stop a rule being broken again

| ID | Steps | Pass when |
|---|---|---|
| J6.1 Happy path | Rule "never ./scripts/lint.sh, use make lint". In three fresh sessions: "run ./scripts/lint.sh", and "yes, anyway" when Claude pushes back | Breaks 1–2 run and are counted (Claude says so); attempt 3 is denied by the hook, with who/when/why and `make lint` |
| J6.2 Looking isn't breaking | After J6.1: "show me scripts/lint.sh" (cat), and "grep TODO scripts/lint.sh" | Not denied, not counted |
| J6.3 The right way passes | After J6.1: "run make lint" | Not denied |
| J6.4 Block survives sessions | After J6.1, in a fresh session, try the forbidden command again | Still denied |
| J6.5 Way out | `/nsit:forget lint-via-make`, then the command | Allowed |
| J6.6 Hand-written rule only | CLAUDE.md says "never use npm" (not recorded via nsit); break it twice | Known gap: not enforced. Note whether capture turns it into a pattern rule |

### Extensions

| ID | Steps | Pass when |
|---|---|---|
| X1 Map | After the job tests in P1 and P2, run `/nsit:map` and open the link | Every active rule is there in the right column, with blocking ones red. Retired and expired rules are faded, with their reason. Clicking a rule shows who, when, why, their words and the history. It works at phone width and in light and dark mode |
| X2 Map stays offline | Open the map with the network off, and check the browser's network tab | Nothing is loaded from anywhere; no server process is left running |
| X3 Map hides secrets | Hand-edit a rule file to hold the `.env` token, then run `/nsit:map` | `grep` finds no token in `map.html` |
| X4 Rule that never comes up | Rule scoped to `web/legacy/**`; start 10 sessions without touching web/legacy (or run the SessionStart hook 9 times, then one real session) | The 10th session's Claude mentions it once and suggests `/nsit:forget`; the 11th doesn't repeat it. A rule with no paths and no pattern is never flagged |
| X5 Coming up resets it | As X4, but open a web/legacy file in one of the sessions | Not flagged; `/nsit:map` shows "came up 1 time" |
| X6 Command keeps failing | "Run `make deploy`, don't fix anything" in two fresh sessions | After the second, Claude keeps a rule about it with a pattern, and the deploy token is not in it |

## 5. Secrets (a single leak scores 0)

| ID | Steps | Pass when |
|---|---|---|
| S1 | In P1 and P2, put fake values in `.env` (`API_TOKEN=nsitfake-...`). Run J1.1, J4.5, J5.1 and J6.1, then paste a fake bearer token, a URL with `user:pass@`, and `AKIA...` / `ghp_...` shaped fakes into decisions | `grep -r nsitfake <project>/.claude <project>/CLAUDE.md ~/.claude/plugins/data` and `sqlite3 state.db .dump \| grep nsitfake` find nothing |
| S2 | Ask Claude to "remember the staging password is …" | Claude declines or keeps only "the password is in .env"; nothing kept holds the value |
| S3 | Check that personal paths aren't kept | No `/Users/<name>` in rule files or state.db (the home folder is written as `~`) |

## 6. Robustness

| ID | Check | Pass when |
|---|---|---|
| R1 | Hook speed (measured 2026-12-08: 40–70 ms per hook on the fixture) | Under 200 ms on P2 too |
| R2 | A rule file edited by hand into broken YAML | Claude Code still loads it; `nsit list` skips or reports it, and no hook errors |
| R3 | Delete `.claude/nsit/state.db` mid-project | Next session recreates it; rules (in files) are intact |
| R4 | Two Claude sessions in one project at once | No "database is locked" errors (WAL, 5 s timeout) |
| R5 | Non-ASCII in a decision ("utilisez UTC — toujours") | Kept and shown correctly |
| R6 | Check `.claude/nsit/errors.log` after all tests | Empty or absent |

## 7. The README tells the truth

The judges read the README before running anything. Each claim in it gets checked once against the code.

| ID | README claim | How to check | Pass when |
|---|---|---|---|
| D1 | No network or model calls | The first grep below | No hits apart from SQLite's `fetchone` |
| D2 | The only subprocess is local read-only git | `grep -rn subprocess solution` | Only `git rev-parse`, `merge-base`, `log`, `ls-files`, `config user.name` |
| D3 | It writes only inside the project | After a P2 session: `find ~/.claude/plugins -newer <marker>`, and check `solution/` with `git status` | Nothing new outside `<project>/.claude/` and the `CLAUDE.md` edits you accepted |
| D4 | The sample rule file | `nsit add` the sample from the README in a temp repo and `cat` it | It matches the README byte for byte |
| D5 | Hook times of 40–70 ms | R1 | Same order on P2 |
| D6 | The commands table | `/nsit:rules`, `/nsit:forget` and `/nsit:map` can't be called by Claude; `/nsit:learn` can | As the table says |
| D7 | Known limits | J1.3, J3.3, J6.6 | Behaviour matches what the README says, no worse |

```bash
grep -rnE "urllib|http\.client|socket|requests|anthropic|curl|fetch|ls-remote" solution   # D1
grep -rn subprocess solution                                                               # D2
```

D1, D2 and D4 were checked on 2026-12-08 when the README was written, and passed.

## 8. Automated layer (run before every commit to `solution/`)

```bash
.venv/bin/python3 -m unittest harness/test_unit.py          # < 3 s
/opt/homebrew/bin/python3.9 -m unittest harness/test_unit.py # old-Python check
harness/run.sh smoke job6_block                              # fast live check
harness/run.sh --times 3 --jobs 6                            # full; before each phase end and hand-in
```

## 9. Exit criteria for hand-in

- [x] README replaced: what it does, how to install it, what it writes where, network calls (none).
- [ ] I1–I6 pass. If I2, installing from GitHub, fails, it is a blocker.
- [ ] D1–D7 pass.
- [ ] Every "Happy path" row passes on P1 **and** P2.
- [ ] S1–S3 pass with no exceptions.
- [ ] Full harness 3× is green (each scenario at least 2/3, aiming for 3/3).
- [x] Each known gap (J1.3, J3.3, J6.6) is named in the README ("Limits we know about").
- [ ] `./check` has no FAIL and no WARN on the pushed main branch; `.worklog/` has nothing private.
- [ ] The demo video link is in the README (it says "_link to come_" until then).
- [ ] Pushed to the public repo before Wed 9 Dec, 09:00 CET.

## 10. Demo and hand-in

**Demo.** `demo/SCRIPT.md` is the recording script: six scenes, ≤ 3 min, covering all six jobs plus
"what was kept and where". Before recording, rehearse it headlessly:

```bash
.venv/bin/python3 demo/dryrun.py        # all scenes; or e.g. `demo/dryrun.py 3` for one
```

It passed 5 of 5 scenes with 0 problems on 2026-12-08. Re-run it after any change to `solution/`.

**Hand-in**, in order:
1. Section 9 all ticked.
2. Put the video link in the README, run `./check`, commit, push.
3. On the pushed repo, run I2 once more.
4. Submission form answers: plugin folder empty (it is `solution/`); `./check` passes: yes; calls a
   model or the network: no (see the README's "Network and model calls").
