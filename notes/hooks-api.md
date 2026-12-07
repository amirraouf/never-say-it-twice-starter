# Hooks API notes (Claude Code 2.1.217)

Taken from the docs on 2026-12-05: https://code.claude.com/docs/en/hooks, /hooks-guide,
/plugins/manifest-reference, /memory. Only what we use. Re-check against the docs before relying on
anything not listed here.

## Events we use

| Event | Matcher | Event-specific input | Can block? |
|---|---|---|---|
| `SessionStart` | `startup`, `resume`, `clear`, `compact`, `fork` | `source`, optional `model` | no |
| `UserPromptSubmit` | none (always fires) | `prompt` | yes |
| `PreToolUse` | tool name (`Bash`, `Edit`, `Write`, ...) | `tool_name`, `tool_input`, `tool_use_id` | yes |
| `PostToolUse` | tool name | `tool_name`, `tool_input`, `tool_response`, `tool_use_id`, optional `duration_ms` | no (already ran) |
| `PostToolUseFailure` | tool name | `tool_name`, `tool_input`, `tool_use_id`, `error` (string), optional `is_interrupt` | no |
| `Stop` | none | `stop_hook_active`, `last_assistant_message` | yes |
| `InstructionsLoaded` | `load_reason` | `file_path`, `memory_type`, `load_reason` (`session_start`, `nested_traversal`, `path_glob_match`, `include`, `compact`), optional `globs`, `trigger_file_path` | no, observability only |

Common input on every event (stdin JSON): `session_id`, `transcript_path`, `cwd`, `permission_mode`,
`hook_event_name`, and `prompt_id` (absent before the first prompt).

`tool_input` per tool:
- Bash: `command`, `description`, `timeout`, `run_in_background`
- Write: `file_path`, `content`
- Edit: `file_path`, `old_string`, `new_string`, `replace_all`
- Read: `file_path`, `offset`, `limit`

File tools always receive an absolute `file_path`.

`PostToolUseFailure` does not fire for unknown tools, validation errors, permission denials, or a
cancelled tool. We still need to confirm whether a non-zero Bash exit counts as a failure; the harness
`smoke` scenario checks this.

## Exit codes

| Exit | Meaning |
|---|---|
| 0 | Success. Stdout is parsed as JSON only if it is exactly one JSON object |
| 2 | Blocks on events that can block; stderr becomes the reason |
| other | Non-blocking error; the action goes ahead |

Plain stdout on exit 0 becomes context only for `SessionStart` and `UserPromptSubmit`.

## Output JSON

Any event's fields go inside `hookSpecificOutput`, which must contain `hookEventName`. If they are put
at the top level, they are silently ignored.

Block a Bash command (exit 0). This holds in every permission mode, `bypassPermissions` included:
```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse",
  "permissionDecision": "deny",
  "permissionDecisionReason": "Use pnpm, not npm (amir, 2026-12-05: lockfile conflicts broke CI)"}}
```
`permissionDecision` is one of `allow`, `deny`, `ask` or `defer`. When hooks disagree, deny wins over
defer, then ask, then allow. `continue:false` alone does **not** block a tool call.

Add context (SessionStart, UserPromptSubmit, PostToolUse, PostToolUseFailure, Stop):
```json
{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "..."}}
```

Block stopping (the agent keeps going and receives `reason`):
```json
{"decision": "block", "reason": "..."}
```
If `stop_hook_active` is true, exit 0 so the agent can stop. After 8 blocks in a row with no tool call
between them, Claude Code ignores the hook (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`).

Universal fields: `continue` (default true), `stopReason`, `systemMessage` (shown to the user).

## Limits and behaviour
- `additionalContext`, `systemMessage` and plain stdout are each capped at 10,000 characters. Anything
  longer goes to a file, and Claude sees only a 2,000-character preview.
- Write context as plain statements of fact, not imperative "system" text, which can trip
  prompt-injection defences.
- Default timeouts: 600 s for command hooks, 30 s for UserPromptSubmit. We set 5–10 s per hook.
- Hooks that match the same event run in parallel.
- Hooks run in Claude's cwd. Use `CLAUDE_PROJECT_DIR` to find the project root.
- With `-p`, the folder counts as trusted, so project hooks run without a dialog.

## Plugin specifics
- `hooks/hooks.json` must have a top-level `"hooks"` key that wraps the event map.
- Env vars passed to hook processes: `CLAUDE_PLUGIN_ROOT` (install dir, read-only), `CLAUDE_PLUGIN_DATA`
  (`~/.claude/plugins/data/<id>/`, persistent), `CLAUDE_PROJECT_DIR`.
- These are **not** set in the Bash tool's environment. Inside SKILL.md bodies, `${CLAUDE_PLUGIN_ROOT}`
  is replaced with the real path.
- `bin/` is added to the Bash tool's PATH, after the user's PATH.
- Quote `"${CLAUDE_PLUGIN_ROOT}"` in shell-form commands; otherwise `claude plugin validate` warns.
- Skills live in `skills/<name>/SKILL.md` and are called as `/<plugin>:<name>`. `commands/` is the older
  format.

## Memory and rules (job 3, job 5)
- `.claude/rules/**/*.md` is found recursively. A rule with no `paths` loads at launch.
- `paths:` takes a YAML list or a comma-separated string of globs, relative to the project root, and
  supports `**` and `{a,b}`.
- A path-scoped rule loads **lazily**, when Read, Write or Edit (or `cat`/`head`) touches a matching
  file. After `/compact` it is gone until a matching file is touched again.
- "`paths` is the only field Claude Code reads from a rule; any other field is ignored without an
  error." Our extra `nsit:` frontmatter is safe.
- Malformed YAML frontmatter is ignored, and the rule then loads as if it had no `paths`.
- `--setting-sources project,local` still loads project rules (since v2.1.211).
- Block-level `<!-- -->` comments are stripped before injection.
- Target length: under 200 lines per CLAUDE.md.
