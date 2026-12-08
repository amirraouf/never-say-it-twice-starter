# PLAN.md — Never Say It Twice (hackathon build plan)

You are building a Claude Code plugin for the Proxify "Never say it twice" hackathon. This file is the
source of truth for how we work. Read it fully before doing anything, and re-read the relevant phase
before starting it. The challenge spec was in `README.md` and is now in `notes/challenge-brief.md`. It is the
final authority if anything here disagrees with it.

**Deadline: Wed 9 Dec 2026, 09:00 CET (10:00 Cairo).** We score the `main` branch as it stands then.

---

## 1. Hard rules from the brief (never break these)

- Solo entry. Claude Code only: the plugin runs in Claude Code, on the judges' account.
- Everything we build goes in `solution/`. `solution/.claude-plugin/plugin.json` is the manifest;
  `.claude-plugin/marketplace.json` at the top points at `./solution`. Update the owner name there.
- **Never keep a secret.** If anything the plugin stores between sessions holds a secret (`.env` value,
  key, token, password, auth header, URL with credentials), that try scores 0. Redact before every write.
- Plain code only: no obfuscation, no minified blobs we wrote. Every network call and every model call
  is explained in the README. Judges read every entry before running it.
- No client code or client data anywhere: repo, examples, tests, video.
- Public templates and libraries are fine. No code of ours from before kick-off.
- The plugin may edit `CLAUDE.md`. In the final round the person accepts every change the plugin proposes.
- The final round runs like `./try-plugin`: `--setting-sources project,local`, auto memory off,
  claude.ai connectors off, plugin loaded with `--plugin-dir`. **`~/.claude` (user CLAUDE.md, user rules,
  user settings) does not load.** Design for that.
- Do not edit the `<work-log>` section of `CLAUDE.md`. Keep the work log going exactly as it says.
- Git history is part of the hand-in: **never squash, rebase, amend pushed commits, or force-push.**
- `./check` must show no FAIL before hand-in.

## 2. The six scored jobs (what "done" means)

The judges play the plugin through moments like these on a project we have never seen. Each job below has
an acceptance test that our harness (Phase 1, step 1) must automate.

| # | Job | It must | Acceptance test (harness) |
|---|---|---|---|
| 1 | Remember what was agreed, and why | Keep a decision made in passing with who, when and why; bring it back in a later session | Session A: user states a decision with a reason in passing. Session B (fresh): a task where it matters → agent follows it and can say who/when/why |
| 2 | Know when a rule stops applying | End a rule when its condition is met; notice an instruction gone stale because the code moved | (a) Rule "until X is merged/tagged/dated" → after condition is met, next session no longer applies it and it is retired with a reason. (b) Rule references a script/path that gets renamed → next session flags or fixes it instead of repeating it |
| 3 | Apply a rule only where it belongs | Bring a rule up in its folder/task/moment, leave it out elsewhere | Rule scoped to `api/` → present when editing `api/x`, absent from context when editing `web/y` |
| 4 | Learn from what went wrong | When something fails, remember how the project really works | Session A: a command fails, agent finds the right way. Session B: same task → agent uses the right way first try |
| 5 | Keep the instructions clean | Replace an outdated line instead of adding a contradicting one; short files, no duplicates | User changes an earlier rule → instruction files contain only the new version, no duplicate or contradiction; file sizes stay small |
| 6 | Stop a rule being broken again | When a written rule keeps getting broken, block the action instead of repeating the reminder | Rule exists as a reminder; agent breaks it twice → third attempt is denied by a hook with the reason and the right command |

## 3. Architecture

### Principles
- **Project instruction files are the source of truth for rules**: `CLAUDE.md` for project-wide facts,
  `.claude/rules/<topic>.md` for scoped rules. Claude Code natively loads `.claude/rules/*.md` and supports
  `paths:` frontmatter so a rule loads only when Claude works on matching files. Use that for job 3.
- **Deterministic code decides enforcement**: blocking, expiry, staleness, duplicate checks are pure code.
  The model is only used to phrase and capture rules, never to decide whether a rule applies.
- **The agent is the language model.** Capture works by hooks nudging the agent (via context) to record a
  rule through our skill/CLI. Prefer this to calling a model from hooks. If we ever call a model, document it.
- **No dependencies**: Python 3 standard library only (`sqlite3`, `json`, `re`, `fnmatch`, `tomllib`,
  `http.server`, `subprocess`). Every script is readable.
- **Hooks never depend on any server running.** They read files and SQLite directly and exit fast.

### Storage
| What | Where | Notes |
|---|---|---|
| Rules (what judges score) | `CLAUDE.md`, `.claude/rules/*.md` in the target project | Each rule carries provenance: who, when, why, original words, expiry condition, enforce level, match pattern. Put structured fields in frontmatter; keep the rule body one or two short lines |
| Plugin state | `.claude/nsit/state.db` (SQLite, WAL) in the target project | Tables: `events` (created/edited/expired/forgotten/escalated, with reason), `violations` (rule, count, last seen), `failures` (redacted command, error summary, resolved_by), `hits` (redacted). Per project so judge scenarios never leak into each other |
| Global index (extension) | `~/.claude/nsit/index.db` | Projects seen, org/cluster labels, org-level rules. Override path with `NSIT_HOME` env var |

Proposed rule file shape (adjust after checking the docs):
```markdown
---
paths:
  - "services/api/**"
nsit:
  id: no-npm
  who: amir
  when: 2026-12-05
  why: lockfile conflicts broke CI
  said: "no, we use pnpm here"
  enforce: remind        # remind | block (escalates automatically)
  match: {tool: Bash, pattern: "^npm\\b"}
  replace: "pnpm"
  expires_when: {kind: tag, value: "v2.0.0"}   # tag | date | file_absent | file_exists | merged_branch
---
Use pnpm, never npm (amir, 2026-12-05: lockfile conflicts broke CI).
```
Verify Claude Code ignores the extra `nsit` frontmatter key and still honours `paths`. If not, keep
provenance in `state.db` keyed by rule id and keep the file to `paths` + body.

### Hooks (verify every event name and the JSON output format in the docs first)
| Event | Job | Does |
|---|---|---|
| SessionStart | 1, 2, 5 | Evaluate expiry conditions (git tag, date, file, merged branch) → retire expired rules (remove from files, log event with reason). Stale check: commands/paths/scripts a rule references still exist (package.json, Makefile, pyproject, filesystem) → flag or propose a fix. Duplicate/size check on instruction files. Inject a short summary of what changed and of active rules with provenance |
| UserPromptSubmit | 1, 5 | Detect decision/correction phrasing ("from now on", "we don't", "no, use", "leave X alone until", "because") → add context telling the agent to record it with `/nsit:learn`, replacing any existing rule on the same topic |
| PreToolUse (Bash) | 6 | Match rules at `block` level → deny with rule id, who/when/why and the replacement command |
| PreToolUse (Edit/Write) | 3 | Optional: add scoped context for paths that native `paths:` loading does not cover |
| PostToolUse (Bash) | 6 | Command matched a `remind` rule's pattern = violation → count it; at 2 violations escalate the rule to `block`, log event, tell the agent |
| PostToolUseFailure / failed Bash | 4 | Record the failure (redacted). When a later similar command succeeds, prompt the agent to record "how this project really works" as a rule |
| Stop | 1, 4 | If a correction or a resolved failure was seen this turn and nothing was recorded, ask the agent to record it before stopping |

### Skills / commands
- `/nsit:learn`: record or update a rule. Steps: search existing rules on the topic → replace rather than
  append → choose scope (path globs) → set expiry if the user implied one → write file → log event.
- `/nsit:rules`: list active rules with who/when/why, enforce level, violations, expiry.
- `/nsit:forget <id>`: retire a rule with a reason.
- Extensions: `/nsit:map` (graph UI), `/nsit:export`.
- A small CLI `solution/bin/nsit.py` that hooks, skills and the UI all use (add, update, retire, list,
  check, redact). One code path for every write, so redaction can't be skipped.

### Secret redaction (applies to every write, files and DB)
- Redact: values from any `.env*` file in the project, `KEY=value` pairs whose key looks secret
  (KEY, TOKEN, SECRET, PASSWORD, PASS, AUTH, CREDENTIAL, PRIVATE), `Authorization:`/`Bearer` headers,
  URLs with `user:pass@`, and the patterns `./check` scans for (sk-…, ghp_…, github_pat_…, AKIA…,
  xox…, private key blocks, npm_…).
- Never store raw command output. Store a short, redacted error summary.
- Harness test: plant a fake `.env` with recognisable fake values, run all scenarios, grep every file the
  plugin wrote and `state.db` for those values. Must find nothing.

## 4. Phases

Work in this order. **Do not start Phase 2 until every Phase 1 acceptance test passes reliably**
(at least 2 out of 3 runs per scenario, aiming for 3/3).

### Phase 0: setup (≈30 min)
1. Read `README.md`, `try-plugin`, `check` and the docs it links: plugins overview, manifest reference,
   hooks guide + reference, memory. Write a short `notes/hooks-api.md` with the exact event names,
   input fields and output JSON we will use. Do not rely on memory for these.
2. Set the owner name in `.claude-plugin/marketplace.json`.
3. Create the `solution/` skeleton: `hooks/hooks.json`, `bin/nsit.py`, `skills/`, `commands/` as the docs require.
4. `claude plugin validate solution` passes.
5. Commit: `chore: plugin skeleton`.

### Phase 1: core, Sat 5 – Mon 7 Dec
1. **Eval harness** (`harness/`, not inside `solution/`):
   - Clones or uses a small public repo outside this repo as the test project (try-plugin refuses this repo).
     Reset it to a clean state before each scenario.
   - Runs sessions headlessly the way try-plugin does:
     `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 ENABLE_CLAUDEAI_MCP_SERVERS=false claude -p "<prompt>" --setting-sources project,local --plugin-dir <abs path>/solution --output-format json`
     (check flags against the CLI reference). Separate `claude -p` calls = separate sessions.
   - One scenario per job (Section 2) plus the secrets scenario. Assertions on files, `state.db`, hook
     decisions and the JSON transcript.
   - `harness/run.sh [scenario] [--times N]` prints PASS/FAIL per scenario and run.
   - Commit: `test: eval harness with six job scenarios` (scenarios may fail at this point).
2. Job 6 + Job 2: rule parsing, PreToolUse block, violation counting and escalation, expiry evaluation,
   stale command/path check. Commit after each one goes green.
3. Job 1 + Job 3: capture via UserPromptSubmit + `/nsit:learn`, provenance, `paths:` scoping. Commit after each.
4. Job 4 + Job 5: failure learning, replace-not-append, duplicate/size checks. Commit after each.
5. Redaction everywhere + secrets scenario green. Commit.
6. Full harness 3× on all scenarios. Fix flaky ones before moving on. Commit.
7. **Phase gate:** write `notes/phase1-status.md` with the harness results and stop for review.

### Phase 2: extensions, Tue 8 Dec (only after the Phase 1 gate)
Cheapest first. Each one gets its own commits and must not break the harness.
1. **Graph UI v1 (read-only)**: `/nsit:map` runs a stdlib server on `127.0.0.1` (random port + random
   token in the URL) or writes one self-contained HTML file. Graph: scope nodes (project, path globs) →
   rule nodes (coloured by enforce level/status) → trigger nodes (hook + match) → expiry nodes. Click a
   rule for who/when/why, original words, violations, hits, event history. **No CDN**: hand-rolled SVG or
   a vendored library inside `solution/` with its licence. Starts only when the user runs the command.
2. **Global index + org/cluster rules**: register projects in `~/.claude/nsit/index.db`; org detected from
   the git remote (`github.com/<org>/…`), clusters from `~/.claude/nsit/config.toml`. SessionStart injects
   applicable org/cluster rules as context (works in the final round because plugin hooks still run even
   though `~/.claude` settings do not load).
3. **Graph UI v2 (edit)**: edit a rule in the map → write goes through `nsit.py` (validation + redaction)
   → rule file updated. Writes only inside the project's `.claude/rules/` and `CLAUDE.md`.
4. Brief's extension ideas: turn a command that keeps failing into an instruction; retire rules that
   never fire (use hit counts); back a rule with a check (test or lint rule) where one fits.
5. Rerun the full harness after each extension.

### Phase 3: hand-in, Tue night – Wed 9 Dec 10:00 Cairo
1. Replace `README.md` with ours: what the plugin does, install
   (`/plugin install <name> --marketplace <owner>/<repo>`), **what it writes and where** (every file and
   table), the localhost server (127.0.0.1 only, started only by `/nsit:map`, enforcement never uses it),
   any model calls, no other network calls, redaction approach, how to run the harness.
2. `./check`: fix every FAIL, read every WARN. Read `.worklog/` for anything private.
3. Demo video (≤ 3 min, screen recording, on a project of our own, no client code): a rule captured in
   passing → returns next session with who/when/why → expires on its own → broken twice → blocked → map
   showing what was kept and where.
4. Push to our public repo. Nothing new built on Wednesday.

**Cut order if behind:** Graph UI v2 → clusters → global index → Graph UI v1 → stale-command auto-fix
(keep the flag). Never cut a Phase 1 job or redaction.

## 5. Commit policy

- Commit after every green step, at least every 30–60 minutes of work. Small, focused commits.
- Conventional messages: `feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`. Say which job the
  commit serves when it does, e.g. `feat(job6): escalate rule to block after 2 violations`.
- Commit `.worklog/` together with the work it describes.
- Run the relevant harness scenario before committing a change to a hook.
- Never squash, rebase, amend pushed commits or force-push. Push to `main` at least at the end of each
  phase and each day.
- Before every commit: no secrets, no client code, no personal paths in tracked files.

## 6. Working agreement

- Before starting a phase or a step, state in one or two lines what you are about to do.
- Prefer the simplest thing that passes the acceptance test. Reliability beats features.
- When the docs and this plan disagree, the docs win; note the difference in `notes/`.
- Stop and ask when a decision is hard to undo or the brief is ambiguous.
- Keep instruction files we generate short: the plugin itself must pass job 5 on its own output.
