# Where the docs differ from PLAN.md

Found during Phase 0 (2026-12-05). The docs win over PLAN.md. See `hooks-api.md` for details.

1. **The plugin is renamed `nsit`**, so commands are `/nsit:learn`, `/nsit:rules` and `/nsit:forget`.
   With the old name they would have been `/never-say-it-twice:learn`. Install with
   `/plugin install nsit --marketplace <owner>/<repo>`.
2. **Python 3.8+ stdlib, no `tomllib`.** The `python3` on this machine is 3.9. The cluster config
   becomes `config.json`. Rule frontmatter needs a small parser of our own for the YAML subset we write.
3. **Extra frontmatter keys are safe.** Claude Code reads only `paths`. The rule body must still state
   who, when and why in plain words, because that text is what Claude sees.
4. **Scoped rules load lazily**, when a matching file is read, written or edited. They do not load at
   session start, and they drop out after `/compact`. The PreToolUse(Edit/Write) hook becomes the
   fallback for compaction only.
5. **`InstructionsLoaded`** shows which rule files loaded and why. The harness uses it to prove job 3.
6. **`PostToolUseFailure`** is its own event, with an `error` string. Job 4 uses it. The harness
   `smoke` scenario confirmed that a non-zero Bash exit fires `PostToolUseFailure`, not `PostToolUse`.
   So job 6 violation counting must listen to both.
7. **Write context as facts, not commands.** Each `additionalContext` is capped at 10,000 characters,
   and imperative "system" phrasing can trip prompt-injection defences.
8. **`bin/` is on the Bash PATH.** The CLI is `solution/bin/nsit`, so the agent can run it as `nsit ...`.
9. **Skills, not `commands/`.**
10. **The global index lives in `${CLAUDE_PLUGIN_DATA}`**, not `~/.claude/nsit/`. The `NSIT_HOME`
    override stays.
11. **Size limit for job 5:** the docs target under 200 lines per CLAUDE.md.
