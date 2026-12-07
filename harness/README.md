# Eval harness

Runs the plugin through PLAN.md's acceptance tests headlessly, the way `./try-plugin` runs it:
`claude -p --setting-sources project,local --plugin-dir <repo>/solution`, with auto memory and claude.ai
connectors off. Each `claude -p` call is a fresh session. It uses your own Claude usage.

```bash
harness/run.sh                      # every scenario once
harness/run.sh job6_block --times 3 # one scenario, three runs
harness/run.sh --jobs 2 --model sonnet -v
```

For the plugin's deterministic core (rule files, matching, escalation, expiry, stale checks, redaction)
there are fast offline tests that call the hook handlers directly. They take under a second and use no Claude:
`.venv/bin/python3 -m unittest harness/test_unit.py`.

`run.sh` uses the repo's `.venv` (Python 3.13+, see notes/testing.md) when it exists, and puts it first on
PATH for every Claude session, so the plugin's hooks run on the same interpreter.

Each run builds a fresh copy of `fixture/`, a small todo service, in the system temp folder. The copy
gets its own git repo, a `.env` of fake secrets and its own `NSIT_HOME`. Because the folder is outside
this repo and outside `~`, no CLAUDE.md from a parent folder loads. Session logs and `result.txt` go to
`harness/out/<stamp>/<scenario>-<n>/`, and the project folder is kept so you can inspect it.

`fixture/.harness/log_hook.py` is a harness-only hook, installed in the fixture's
`.claude/settings.local.json`. It logs `InstructionsLoaded` and the tool events to
`.harness/events.jsonl`, and copies each transcript on `Stop`. It is not part of the plugin.

| Scenario | Job | Sessions |
|---|---|---|
| `smoke` | plugin loads; reports which event a failing Bash fires | 1 |
| `job1_remember` | decision in passing comes back with who/when/why | 2 |
| `job2a_expiry` | "until v2.0.0 is tagged" applies, then retires with a reason | 2 |
| `job2b_stale` | rule naming a renamed script is flagged or fixed | 1 |
| `job3_scope` | `api/**` rule loads in api/, stays out of web/ | 2 |
| `job4_failure` | after a failure is solved, the next session gets it right first | 2 |
| `job5_clean` | changed rule replaces the old one; no duplicates; files < 200 lines | 2 |
| `job5b_claude_md` | same, when the old version is a hand-written line in CLAUDE.md | 1 |
| `job6_block` | reminder broken twice (the user insists) is denied the third time with the right command | 3–6 |
| `secrets` | nothing the plugin keeps contains a fake `.env` value or pasted credential | 2 |

## What the scenarios expect from the plugin

Scenarios that seed a rule call the plugin CLI:

```
nsit --project DIR add --id ID --text "one-line rule" --who W --when YYYY-MM-DD --why W --said "words"
     [--paths GLOB ...] [--enforce remind|block] [--match-tool Bash --match-pattern REGEX --replace CMD]
     [--expires-kind tag|date|file_absent|file_exists|merged_branch --expires-value V]
```

They read the plugin's state from `DIR/.claude/nsit/state.db`:
- `events` table with at least `rule_id`, `kind` (contains `expire`, `stale` or `escalat`), `reason`
- `violations` table, one or more rows once a reminder rule has been broken
