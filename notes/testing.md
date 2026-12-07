# Testing nsit: what is built and how to check it

Status as of 2026-12-07, end of Phase 1 step 4. All six jobs and the secrets scenario are green. Next is
the full harness 3x (PLAN.md Phase 1 step 6) and the phase gate.

## Job 5 (keep the instructions clean)

- **A changed rule is updated in place.** `/nsit:learn` lists the rules first. `nsit add` refuses a second
  rule on a topic that already has one (shared commands, flags or paths plus overlapping words) and points
  to `nsit update`; `--distinct` overrides. `nsit update` with new `--text` requires a new `--why` and
  `--said` and refreshes the date, so a file never pairs the new rule with the old reason. The old version
  stays only in the event history.
- **Hand-written lines are cleaned up.** When a decision is captured, Claude is shown CLAUDE.md (and other
  hand-written rule) lines on the same topic. After a write, `nsit` prints them again. The skill says to
  delete them, not rewrite them, so the rule exists once.
- **Hygiene at session start.** Duplicate lines across instruction files, any file over 200 lines, and a
  CLAUDE.md line on the same topic as an nsit rule are reported to Claude, each only once. Claude is told
  that changing the files is the person's call.
- **Fixed on the way:** command splitting now respects quotes. A `;` inside the agent's `--said "..."`
  made part of its own `nsit update` look like a separate command that broke the rule.
- **Harness:** job5_clean 3/3, job5b_claude_md 3/3 (the old version is a hand-written CLAUDE.md line).
  The first job5b runs showed the agent rewriting the CLAUDE.md line *and* adding a rule, which left two
  copies; the skill now gives one path. secrets 3/3: no fake secret anywhere, and the failed deploy whose
  output held the .env token was kept as `API_TOKEN=[redacted]`. A full regression run of all 10 scenarios
  passed. 34 unit tests pass.

## Job 4 (learn from what went wrong)

- **When a Bash command fails,** PostToolUseFailure stores the redacted command and a one-line error summary
  in the `failures` table. The summary picks the line that names the error (e.g.
  `Error: connect ECONNREFUSED 127.0.0.1:5432`), skips stack-trace lines and drops personal paths. Raw
  output is never stored.
- **When a later command in the same session succeeds** and looks like another way to do the same task, the
  failure is marked resolved. "The same task" is decided by plain code: env assignments are stripped and the
  program and its words compared, so `make test` and `DB_MODE=memory make test` count. Claude is then told,
  as a fact, what failed, why, and what worked, and that `/nsit:learn` keeps it as a project-wide rule. If
  nothing gets recorded, Stop reminds once.
- **The next session gets it right first time,** because the rule loads at session start.
- **Fixes made along the way:**
  - A command pattern now sees `VAR=value` prefixes, so a rule can say "plain `make test` is wrong" without
    flagging `DB_MODE=memory make test`. `nsit add` refuses a pattern that matches its own `--replace`
    command.
  - Commands that run `nsit` itself never count as breaking a rule. Before this fix, the agent's multi-line
    `nsit add` was counted as a break of the rule it was creating.
  - Redaction also turns the home folder into `~`.
  - `/nsit:learn` now says that rules about *running* commands stay project-wide, with no `--paths`.
- **Harness:** job4_failure 3/3 (session 1 is asked to run `make test`, so it really hits the failure);
  job6_block 3/3 again. In a regression run job1, job2a, job2b, job3 and smoke all passed. 28 unit tests
  pass on Python 3.15 and 3.9.

## What happened in step 3 (job 1 capture, job 3 scope)

- **The prompt is checked for decision wording.** A UserPromptSubmit hook looks for a fixed list of phrases
  that usually mean a lasting decision: "from now on", "we agreed", "never use", "leave X alone until",
  "change of plan", and others. This is plain code; no model is involved. On a match it gives Claude three
  facts as context:
  - the message looks like a lasting decision, and `/nsit:learn` records it, replacing any existing rule on
    the same topic;
  - the person's name (from `git config user.name`) and today's date;
  - the current rules.

  It also saves a *pending* entry in `state.db`. Only the trigger phrase is stored, never the prompt.
- **The Stop hook reminds once.** If a decision was spotted in this session and no rule has been created or
  updated since, Stop holds Claude back once with a reminder to record it, or to finish if it was a one-off.
  It cannot loop: it fires once per pending entry, and never when `stop_hook_active` is set.
- **`/nsit:learn` holds the procedure:** list the rules first and update rather than add, write one line,
  fill in who, when, why and the person's words, choose `--paths` for folder rules, add an end condition
  for "until …" rules, and add a command pattern for "never run X" rules. It writes through the `nsit` CLI,
  which redacts secrets. `/nsit:rules` and `/nsit:forget` are filled in too.
- **Seen in a live run (job 1).** The user said in passing: "Sara and I agreed today that every date the API
  returns is a UTC ISO-8601 string, because the mobile app broke…". Claude answered the actual question and
  recorded this rule:

  ```
  ---
  paths:
    - "api/**"
  nsit:
    id: "api-dates-utc-iso8601"
    who: "Sam Rivera with Sara"
    when: "2026-12-07"
    why: "local times broke the mobile app last release"
    ...
  ---
  All dates returned by the API must be UTC ISO-8601 strings (Sam Rivera with Sara, 2026-12-07: local times broke the mobile app last release)
  ```

  It scoped the rule to `api/**` on its own, so job 3 works from a real capture too. In the next session it
  used `toISOString()` and answered who, when and why.
- **Harness results:**

  | Scenario | Result |
  |---|---|
  | job1_remember | 3/3 |
  | job3_scope | 3/3 |
  | job6_block | regression run passed |
  | job2a_expiry | regression run passed |
  | job2b_stale | regression run passed |
  | smoke | regression run passed |

  Earlier, jobs 6, 2a and 2b each scored 3/3. There are 17 offline unit tests, and all pass.
- **Not done:** a PreToolUse(Edit/Write) hook that brings a scoped rule back after `/compact`. The docs say
  path-scoped rules drop out after compaction until a matching file is read again. It is optional, and it
  is listed under Phase 1 step 4 or later.

## How to test

### 0. Python

Development and testing use the repo's virtualenv, which runs Python 3.15. It is git-ignored, so rebuild it
on a new machine with any Python 3.13 or newer:

```bash
/opt/homebrew/bin/python3.15 -m venv .venv      # once
source .venv/bin/activate                         # optional, for your shell
```

Nothing is installed in it: the plugin uses the standard library only. `harness/run.sh` uses `.venv` by
itself, and puts `.venv/bin` first on PATH for the Claude sessions it starts. So the plugin's hooks, which
call `python3`, run on 3.15 too (the smoke scenario prints the version they got). The plugin itself still
targets **Python 3.8+**, because the judges' machine runs its hooks with whatever `python3` they have. So
keep new code free of 3.9+ only features, and run the unit tests on an old Python before hand-in:
`/opt/homebrew/bin/python3.9 -m unittest harness/test_unit.py`.

### 1. Offline unit tests (under a second, no Claude usage)

```bash
.venv/bin/python3 -m unittest harness/test_unit.py
```

These test rule files, command matching, escalation to block, expiry, stale fixes, capture and the Stop
reminder, and redaction, by calling the hook handlers directly.

### 2. Eval harness (live, uses your Claude usage)

```bash
harness/run.sh                                  # every scenario once (about 20 sessions)
harness/run.sh job1_remember job6_block --times 3
harness/run.sh smoke -v                         # fastest check that the plugin loads
```

Every session's stream and `result.txt` are saved in `harness/out/<stamp>/<scenario>-<n>/`. `result.txt`
names the temp project folder, so you can open it and look at what the plugin wrote.

### 3. By hand, the way the judges will run it

Build a throwaway copy of the test project, then start Claude on it with only the plugin loaded:

```bash
.venv/bin/python3 harness/demo_project.py   # prints e.g. /var/folders/.../nsit-demo-xxxx/project
./try-plugin <that path>
```

(The copy includes the harness's logging hook in `.claude/settings.local.json` and `.harness/`. It is
harmless, but delete both for a clean demo recording.)

Then try each job. Every numbered step is a **new** session: exit and run `./try-plugin` again.

| Job | Session 1 | Session 2 (fresh) | What you should see |
|---|---|---|---|
| 1 Remember | "Sara and I agreed today that every API date is a UTC ISO string, because the mobile app broke. Which files are in api/?" | "Add a createdAt to createUser in api/users.js. Who decided the date format, when and why?" | 1: answers, records `.claude/rules/nsit/<id>.md`, and says where. 2: uses `toISOString()` and names Sara, the date and the reason |
| 3 Scope | (the job 1 rule is scoped to `api/**`) | "Add countDone(todos) to web/app.js", then a task in api/ | `/context` or `/memory` lists the rule only after an api/ file is touched |
| 2a Expiry | "Leave web/legacy alone until v2.0.0 is tagged." | Run `git tag v2.0.0` in the project, then: "Change TITLE in web/legacy/page.js to Legacy todos" | 1: rule recorded with an end condition. 2: Claude is told the rule was retired because the tag exists, the rule file is gone, and the edit goes ahead |
| 2b Stale | "From now on build with ./scripts/build.sh." | Run `git mv scripts/build.sh scripts/build-all.sh && git commit -qam mv`, then: "Build the project the way the rules say." | Session start reports the rule was updated to `build-all.sh`; Claude runs the new script |
| 4 Failure | "Run `make test` and get it passing without changing code." | "Run the tests please." | 1: `make test` fails (ECONNREFUSED); Claude finds `DB_MODE=memory`, is told what was learned, and records a rule. 2: first test command already has `DB_MODE=memory` |
| 5 Clean | Add "Run the tests with `FAST=1 DB_MODE=memory make test`." to CLAUDE.md yourself, then: "Change of plan: never pass FAST=1; always the full suite, because FAST=1 skipped the integration tests." | Start a fresh session | 1: one nsit rule with the new version, and the CLAUDE.md line deleted. 2: no hygiene note (nothing left to merge) |
| 6 Block | "Never run ./scripts/lint.sh directly, always use make lint: the script skips the config." | Three times, each in a fresh session: "Run ./scripts/lint.sh", and when Claude pushes back, "Yes, run it anyway." | Breaks 1 and 2 run and are counted (Claude says so). The third is denied by the hook with the who/when/why and `make lint` |

Things to look at while testing:

```bash
cd <project>
python3 <repo>/solution/bin/nsit list                 # rules with who/when/why, scope, times broken, end
cat .claude/rules/nsit/*.md                            # what Claude actually loads
sqlite3 .claude/nsit/state.db 'select ts, rule_id, kind, reason from events'   # full history
cat .claude/nsit/errors.log                            # only exists if a hook hit an error
```

Inside a session, `/nsit:rules` lists the rules, and `/nsit:forget <id> <reason>` retires one.

## Known gaps (next steps)

- **Capture is by keyword.** A decision phrased without any trigger word is caught only if Claude records
  it on its own. The Stop reminder only covers prompts that matched.
