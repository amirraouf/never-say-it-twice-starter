---
description: Record or update a project rule (a decision, correction, or how this project really works) with who said it, when and why, so later sessions follow it. Use when the person states a lasting decision in passing, corrects you, or says "from now on", "we agreed", "never", "until ...".
argument-hint: [what to remember]
---

Record what the person decided as an nsit rule. The `nsit` CLI does every write and redacts secrets;
never edit `.claude/rules/nsit/` by hand. Run it as:

```
python3 "${CLAUDE_PLUGIN_ROOT}/bin/nsit" <command> ...
```

Steps:

1. **Look first.** Run `nsit list`. If a rule already covers the same topic, change it with
   `nsit update --id <id> --text ... --why ... --said ... --reason "<what changed>"` rather than adding a
   second one, so the files never hold two versions of a rule. A changed rule gets the new reason and words;
   the old ones stay in the history. If the person reversed a rule, update it to the new version; if they
   dropped it, run `nsit retire --id <id> --reason "..."`. `nsit add` refuses a rule on a topic that already
   has one, unless you pass `--distinct` because it really is separate.
   The topic may also be in a hand-written file: `CLAUDE.md`, `CLAUDE.local.md` or another
   `.claude/rules/*.md`. `nsit` prints such lines after a write. The nsit rule now holds the topic, with who,
   when and why, so **delete** each such line that is an older version or says the same thing. Don't rewrite
   it, or the rule would exist twice. Keep `CLAUDE.md` short: one line per fact, no repeats.
2. **Write the rule** as one short line saying what to do (`--text`). Name the exact command, path or value,
   and leave out the why: it goes in its own field. Never put a secret, token, password or `.env` value in
   any field. Describe it instead ("the staging token from .env").
3. **Provenance.**
   - `--who`: the person's name (given in context from git user.name), plus anyone they say agreed,
     e.g. "Sam Rivera with Sara".
   - `--when`: today's date, YYYY-MM-DD.
   - `--why`: the reason they gave, in a few words, or "not stated".
   - `--said`: a short quote of their own words.
   - **Something observed, not decided** (a command that failed and what worked, or one that keeps
     failing): nobody said it, so don't invent a quote or a reason. Use `--who "observed by Claude"`,
     `--why` for the error as seen (e.g. "staging returned 401 in 2 sessions"), and `--said` for the error
     line itself. Write `--text` as what is known ("`make deploy` fails: staging rejects the token; check
     the token before rerunning"), not as an order the person gave.
4. **Scope.** If the rule is about *editing code* in one folder or one kind of file, add `--paths` with
   globs relative to the project root (repeat for several, e.g. `--paths "api/**"`), so it loads only when
   that code is touched. Leave it out when the rule applies everywhere, and always leave it out for rules
   about *running* a command (tests, builds, deploys): those must load whatever file is open.
5. **End condition.** If they said it holds only for a while, add `--expires-kind` and `--expires-value`:
   - `tag v2.0.0`
   - `date 2026-12-31`
   - `merged_branch redesign`
   - `file_absent path`
   - `file_exists path`

   The plugin retires the rule by itself when the condition is met.
6. **Commands.** If the rule forbids a shell command, add `--match-tool Bash`, a `--match-pattern` regex
   that matches the forbidden command (e.g. `'^npm\b'` or `'scripts/lint\.sh'`) and `--replace` with the
   right command. The plugin then counts breaks and blocks the command after the second one. The pattern
   sees the whole command, including `VAR=value` prefixes. It must not match the right command: when the
   right way is the same command with an env var or flag, exclude it, e.g. `'^(?!.*DB_MODE=memory).*make test'`.
   `nsit` refuses a pattern that matches `--replace`. If no clean pattern exists, leave the pattern out.
7. Run `nsit add --id <short-kebab-id> --text ... --who ... --when ... --why ... --said ...` plus any
   options from steps 4–6.
8. Tell the person in one line what was kept and where (the file path `nsit` printed).

If $ARGUMENTS is given, it is what to remember.
