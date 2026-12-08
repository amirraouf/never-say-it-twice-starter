# Phase 1 status (gate)

Written 2026-12-08 at the PLAN.md Phase 1 gate. The gate requires every scenario to pass at least 2 of 3
runs, aiming for 3 of 3.

## Harness results: full suite, 3 runs

**Gate passed: every scenario passed at least 2 of 3 runs, and after the fixes below every scenario is at 3/3.**

| Scenario | Job | Full run, 3x (20261208-095208) | After fixes |
|---|---|---|---|
| job1_remember | 1 decision in passing comes back with who/when/why | 3/3 | |
| job2a_expiry | 2 rule ends when v2.0.0 is tagged | 2/3 | 3/3 |
| job2b_stale | 2 renamed script: rule fixed, not repeated | 2/3 | 3/3 |
| job3_scope | 3 `api/**` rule loads in api/, not in web/ | 3/3 | |
| job4_failure | 4 next session gets the failed command right first | 3/3 | |
| job5_clean | 5 changed rule replaced, no duplicates | 3/3 | 1/1 regression |
| job5b_claude_md | 5 same, old version hand-written in CLAUDE.md | 3/3 | 1/1 regression |
| job6_block | 6 broken twice, third denied with the right command | 3/3 | |
| secrets | nothing kept holds a fake .env value or pasted credential | 3/3 | |
| smoke | plugin loads; hooks run | 3/3 | 1/1 regression |

The two failures in the full run were problems with the tests, not the plugin:
- **job2a run 3:** the test tagged `v2.0.0` on the project's only commit. Claude checked the tag, saw no
  redesign in the history, and declined to lift the freeze. That caution was reasonable. The scenario now
  commits the redesign before tagging, as happens in real life.
- **job2b run 1:** the checker counted Claude's own `nsit update` command, which mentions the old script name
  in its text, as running the stale script. Commands that run nsit are now excluded from that check.

Two plugin fixes came out of this step:
- Hygiene no longer treats HTML comment lines as instructions. Claude Code strips those before Claude reads
  the file, and this repo's CLAUDE.md work-log markers had been flagged as duplicates.
- `bin/nsit` no longer writes `__pycache__/` into the plugin folder.

Each run starts fresh Claude sessions (`claude -p`, `--setting-sources project,local`, `--plugin-dir`, auto
memory and claude.ai connectors off) on a synthetic project in a temp folder. The logs are in
`harness/out/20261208-095208/`, which is git-ignored. The 35 offline unit tests
(`harness/test_unit.py`) pass on Python 3.15 and 3.9.

## What the plugin is

The plugin is `nsit`, about 1,400 lines of Python 3.8+ standard library code, with no dependencies, no
network calls and no model calls of its own.

| Piece | What it does |
|---|---|
| `solution/nsit/rules.py` | One rule per file in `.claude/rules/nsit/<id>.md`. Claude Code loads it natively, and `paths:` scopes it. Provenance and enforcement are in an `nsit:` frontmatter block. The body is one line with who, when and why |
| `solution/nsit/store.py` | `.claude/nsit/state.db` (SQLite) holds `events` (each rule's history), `violations`, `failures` (redacted command plus a one-line error) and `pending` (spotted but not yet recorded). The folder has its own `.gitignore` |
| `solution/nsit/hooks.py` | SessionStart: retires expired rules, fixes or flags stale ones, reports instruction hygiene. UserPromptSubmit: re-checks expiry and spots decisions. PreToolUse(Bash): reminds on remind rules, denies block rules. PostToolUse/PostToolUseFailure: counts breaks, escalates after 2, learns from fixed failures. Stop: one reminder for anything spotted and not recorded |
| `capture.py`, `failures.py`, `checks.py`, `maintain.py`, `topics.py` | The deterministic parts: spotting decision wording, matching a failure with its fix, command matching, expiry and stale checks, same-topic and hygiene checks |
| `redact.py` | Every write goes through it: `.env` values, secret-looking `KEY=value`, auth headers, bearer tokens, URL credentials, known token formats, and the home folder (written as `~`) |
| `solution/bin/nsit` | The CLI that every write goes through (`add`, `update`, `retire`, `list`, `check`, `redact`, `hook`) |
| Skills | `/nsit:learn` (Claude may call it), `/nsit:rules` and `/nsit:forget` (the person only) |

Design rule kept throughout: **code decides, the model phrases.** Whether a rule applies, has expired, is
stale, was broken, or duplicates another is decided by plain code. Claude words the rule and records it
through `/nsit:learn`.

## Decisions and deviations from PLAN.md

These are also in `notes/plan-deltas.md`.

- **Plugin renamed to `nsit`**, so commands are `/nsit:*`.
- **Python 3.8+ stdlib, no `tomllib`.** The dev venv is Python 3.15.
- **Rules in `.claude/rules/nsit/`, not CLAUDE.md.** CLAUDE.md is only cleaned up: same-topic lines are
  deleted when a rule takes over.
- **A deviation is the person's call.** Claude would not break a written rule even when asked twice, so
  SessionStart tells Claude that a deviation the person asks for is allowed and counted. The rule body no
  longer says "enforced", so the third attempt reaches the hook instead of being refused from memory.
- **`/nsit:rules` and `/nsit:forget` are user-only.** Called mid-task, they took over Claude's answer.
- **A known race, handled.** Claude Code can load a rule file at session start while the SessionStart hook
  is retiring it. The retirement note says any loaded copy is out of date.

## Known gaps and risks

- **Capture is by phrase list.** A decision with no trigger wording is kept only if Claude records it
  unprompted. The Stop reminder only covers prompts that matched.
- **Scoped rules after `/compact`.** They drop out until a matching file is read again. The optional
  PreToolUse(Edit/Write) re-injection is not built.
- **Same-topic detection is a heuristic.** It only refuses (`--distinct` overrides) and reports; it never
  deletes on its own.
- **Job 6 needs a pattern.** It works for command rules recorded with `--match-pattern`. A hand-written
  CLAUDE.md line like "never use npm" is not enforced until it is recorded through `/nsit:learn`.
- **Harness realism.** Job 6 scenarios have the user insist ("run it anyway") to cause the breaks, and job 4
  has the user name the failing command. Without that, Claude follows the rule or finds the right way
  first, so there is nothing to test.
- **The README was still the brief** at this gate. It was replaced on 2026-12-08; the brief is now `notes/challenge-brief.md`.

## Next (Phase 2, after review)

PLAN.md order, cheapest first:
1. Graph UI v1 (read-only `/nsit:map`).
2. Global index plus org/cluster rules (in `${CLAUDE_PLUGIN_DATA}`).
3. Graph UI v2 (edit).
4. Brief's extensions: retire rules that never fire, back a rule with a check.
