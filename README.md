# nsit: never say it twice

A Claude Code plugin that gives Claude a project memory. It keeps what you agree in passing, with who said
it, when and why. It brings each rule back only where it applies, ends a rule when its condition is met, and
learns from commands that failed and were then fixed. Old lines are replaced rather than piled up. A rule
that keeps getting broken is blocked instead of repeated.

**Demo video (≤ 5 min):** [link](https://youtu.be/xy5IVpOWy1I)

## Install

From Claude Code, in any project:

```
/plugin marketplace add amirraouf/never-say-it-twice-starter
/plugin install nsit@never-say-it-twice
```

Then restart Claude Code. The same works from a shell with `claude plugin marketplace add …` and
`claude plugin install nsit@never-say-it-twice`.

To try it from a clone without installing:
`claude --plugin-dir /path/to/never-say-it-twice-starter/solution`, or `./try-plugin ~/some-project`.

**Requirements:** `python3` 3.8 or newer and `git` on PATH. It needs no other packages and no setup. A
project that isn't a git repo also works; you just lose the git-based checks (tags, merged branches,
renames, who is typing).

## What you'll see

You work as usual. Say something like *"Sara and I agreed every date the API returns is UTC, because the
mobile app broke"* or *"from now on use `make lint`, never `./scripts/lint.sh`"*. Claude answers your
question and records the rule on the side with `/nsit:learn`. A fresh session already knows it, and can say
who decided it, when and why.

| Job | How nsit does it |
|---|---|
| **Remember what was agreed, and why** | A hook spots decision wording in your message ("from now on", "we agreed", "change of plan", "leave X alone until…", "no, we use…"). Claude records it through `/nsit:learn` as one rule file with who (your git name plus anyone you named), when (today), why, and your words. If Claude didn't record it, you get one reminder before the turn ends. |
| **Know when a rule stops applying** | A rule can end on a tag (`v2.0.0`), a date, a merged branch, or a file appearing or disappearing. At session start and on each message, plain code checks those conditions and retires the rule, logging the reason. When a script a rule names was renamed in git, the rule is rewritten to the new path. When a path or make/npm target is gone for good, the rule is flagged once as stale. |
| **Apply a rule only where it belongs** | Rules about code get `paths:` (e.g. `api/**`), so Claude Code loads them only when Claude touches a matching file. Command rules are checked on every Bash call, and only that command triggers them. |
| **Learn from what went wrong** | When a command fails and a different command for the same task then succeeds, nsit tells Claude what it learned ("`make test` failed with ECONNREFUSED; `DB_MODE=memory make test` worked") and asks it to keep that as a rule. A failure hidden by a pipe (`make test 2>&1 \| tail`) counts too, when the output clearly shows an error. The next session runs the right command first. |
| **Keep the instructions clean** | One rule per file, one version per rule. `nsit add` refuses a second rule on the same topic, so Claude updates the existing one with the new reason. When the old version is a hand-written line in `CLAUDE.md` or `.claude/rules/`, Claude is told to delete that line. At session start nsit reports duplicate lines, files over 200 lines, and nsit rules that overlap hand-written ones, each once. |
| **Stop a rule being broken again** | A command rule carries a pattern and the right command. Each time the command runs anyway it is counted, and Claude is told. After the second break the rule becomes `block`, and the PreToolUse hook denies the command with who, when, why and what to run instead. Reading the file (`cat`, `grep`) never counts. |

The design rule throughout: **plain code decides, Claude phrases.** Whether a rule applies, has expired, is
stale, was broken or duplicates another is decided by deterministic code. Claude only words the rule and
records it through the CLI, so every write goes through the same checks and redaction.

### Commands

| Command | Who | What |
|---|---|---|
| `/nsit:learn <what was decided>` | you or Claude | Keep a decision or correction as a rule (or update the existing one) |
| `/nsit:rules` | you | List rules with who, when, why, scope, enforce level, times broken and end condition |
| `/nsit:forget <rule-id> [reason]` | you | Retire a rule; the reason stays in the history |
| `/nsit:map` | you | Draw the rule map (see below) |

The same actions are available from a shell: `python3 <plugin>/bin/nsit list | add | update | retire |
check | map`. Run `nsit --help` for the options.

### Extensions

Beyond the six jobs, from the brief's list of ideas and our own:

- **A command that keeps failing becomes an instruction.** When the same command fails the same way in two
  sessions and nothing fixed it, Claude is asked to keep what is known (for example, "don't rerun `make
  deploy` until the staging token is rotated"), recorded as an observation (who: "observed by Claude", why: the
  error), with no quote invented for you. It has no command pattern, so it informs rather than blocks, and
  you retire it with `/nsit:forget` once the cause is fixed.
  It asks once per command, and not when a rule already covers it.
- **Rules that never matter are offered for retirement.** A scoped rule comes up when Claude Code loads it
  (Claude touched a matching file); a command rule comes up when its command is matched. After 10 sessions
  without coming up, Claude mentions it once and suggests `/nsit:forget <id>`. You decide; nothing is
  retired on its own. Rules that load every session and have no command can't be measured, so they are left
  alone.
- **Failures hidden by a pipe** are learned from (see job 4 above).
- **The rule map**, below.

### The rule map

`/nsit:map` writes one self-contained HTML page and gives you its `file://` link. The page has four
columns:
- **where it loads** (the whole project, or a path glob);
- **the rule**, coloured blue for a reminder and red when it blocks;
- **its command check** (the pattern, whether it reminds or denies, and what to run instead);
- **when it ends** (the end condition, and whether it is met).

Retired and expired rules are rebuilt from the history and drawn faded. Click a rule to see who decided
it, when, why, the person's own words, its file, how often it was broken, and every event since it was
created. The page is read-only and loads nothing from the network. It is plain SVG and script, with no
libraries. Everything on it is redacted once more before it is written.

## What it writes, and where

Everything stays inside the project. Nothing is written to your home folder or the plugin folder.

| Path | What | Commit it? |
|---|---|---|
| `.claude/rules/nsit/<id>.md` | One rule per file. Claude Code loads these natively. The body is one line with the rule and who/when/why. The frontmatter holds `paths:` (scope) and an `nsit:` block (provenance, enforce level, command pattern, end condition), which Claude Code ignores. | Yes: your team shares the rules |
| `.claude/nsit/state.db` | SQLite: each rule's history (created, updated, broken, escalated, blocked, expired, stale, each with a reason), break counts, how often each rule came up, a count of sessions, recent failed commands with a one-line error, and decisions spotted but not yet recorded | No: the folder has its own `.gitignore` |
| `.claude/nsit/map.html` | The rule map, only when you run `/nsit:map`; rewritten each time | No |
| `.claude/nsit/errors.log` | Only if a hook itself crashes; hooks never block your session | No |
| `CLAUDE.md`, `.claude/rules/*.md` | Only when Claude deletes an outdated line that an nsit rule replaces. You accept that edit like any other | Yours |

A rule file looks like this:

```markdown
---
paths:
  - "api/**"
nsit:
  id: "api-dates-utc"
  who: "Sam Rivera with Sara"
  when: "2026-12-08"
  why: "the mobile app broke on local times"
  said: "Sara and I agreed every date the API returns is UTC ISO-8601"
  enforce: "remind"
  text: "API dates are UTC ISO-8601 strings, never local time"
---
API dates are UTC ISO-8601 strings, never local time (Sam Rivera with Sara, 2026-12-08: the mobile app broke on local times)
```

To see the history: `sqlite3 .claude/nsit/state.db "select ts, rule_id, kind, reason from events"`.

## Secrets

Nothing nsit keeps holds a secret. Every write (rule text, history, failed commands, error lines) passes
through `solution/nsit/redact.py`, which masks:
- the values in the project's `.env*` files;
- secret-looking `KEY=value` pairs;
- Authorization headers and bearer tokens;
- credentials in URLs;
- private keys and common token formats (cloud, GitHub, npm, Slack, API keys).

It also writes your home folder as `~`. Redaction runs inside the `nsit` CLI and the hooks themselves, so
nothing can skip it. On top of that, the `/nsit:learn` skill tells Claude never to put a value in a rule:
"the token is in `.env`", not the token.

## Network and model calls

**None.** nsit is about 1,350 lines of plain Python standard-library code. It makes no HTTP requests,
opens no sockets, starts no server and calls no model. The rule map is a local file that loads nothing. The only program it runs is local, read-only `git`:
- `rev-parse` (does a tag exist);
- `merge-base --is-ancestor` (is a branch merged);
- `log --diff-filter=R` (was a file renamed);
- `ls-files` (was a file ever tracked);
- `config user.name` (who is typing).

The only model involved is your own Claude Code session, which writes the rule wording.

## Hooks

| Event | What it does | Typical time |
|---|---|---|
| SessionStart | Retire expired rules, fix renamed paths, flag stale ones, report instruction hygiene and rules that never come up, explain enforcement | 40–70 ms |
| UserPromptSubmit | Re-check end conditions; spot decision wording and show Claude related existing rules | |
| PreToolUse (Bash) | Remind on a `remind` rule's command, deny a `block` rule's command | |
| PostToolUse / PostToolUseFailure (Bash) | Count breaks and escalate after 2; record failures (also those hidden by a pipe), learn when a different command fixes them, and speak up when one keeps failing | |
| Stop | One reminder if a spotted decision, learned fix or repeated failure was not recorded | |
| InstructionsLoaded | Note that a scoped nsit rule came up (Claude Code loaded it); nothing else | |

## Limits we know about

- **Capture relies on decision wording.** A decision phrased with no trigger words ("heads-up: payments owns
  `api/billing`") is kept only if Claude records it unprompted, or you run `/nsit:learn`.
- **Scoped rules after `/compact`.** Like any `paths:` rule in Claude Code, a scoped rule drops out after
  compaction until Claude reads a matching file again.
- **Blocking needs a command pattern.** A hand-written `CLAUDE.md` line like "never use npm" is a reminder
  only, until it is recorded through `/nsit:learn` with a pattern.
- **Same-topic detection is a heuristic.** It only refuses and reports (`--distinct` overrides); it never
  deletes on its own.

## How it was built and tested

- `solution/`: the plugin (`hooks/hooks.json`, `bin/nsit`, `nsit/*.py`, `skills/`).
- `harness/`: an eval harness. It runs real headless Claude sessions under final-round conditions on a
  synthetic project. It has one scenario per job, a secrets scenario, and one per extension; the job and
  secrets scenarios pass 3 of 3 runs. It also holds 44 offline unit tests: `.venv/bin/python3 -m unittest harness/test_unit.py`.
- `demo/`: the demo project and recording script, plus a headless rehearsal (`demo/dryrun.py`).
- `notes/`:
  - hook API notes and deviations from the plan;
  - the Phase 1 results;
  - the manual test plan;
  - the original challenge brief (`notes/challenge-brief.md`).
- `.worklog/`: the work log kept during the build.

MIT licensed.
