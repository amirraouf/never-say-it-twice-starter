# Phase 0: docs notes and plugin skeleton

**Their words:**
[pasted: instructions to read PLAN.md, README.md, try-plugin and check; start Phase 0 (fetch the Claude Code docs, write notes/hooks-api.md, set up solution/, make `claude plugin validate solution` pass, commit); report what in the docs changes PLAN.md; then continue with Phase 1 step 1, the eval harness, committing after every green step. About 12 lines]

Answers to my two questions: "Rename to nsit (Recommended)" and "Synthetic fixture (Recommended)".

**What I did:**
- I read PLAN.md, README.md, try-plugin and check. I had three web-fetch helper agents read the docs: the hooks reference, hooks guide, plugins overview, manifest reference and memory pages. They reported back the exact event names, inputs and output JSON.
- I asked two questions: whether to rename the plugin to `nsit`, and which test project to use. I wrote a plan, and it was approved.
- I wrote notes/hooks-api.md and notes/plan-deltas.md (where the docs differ from PLAN.md).
- I renamed the plugin to `nsit`, set the marketplace owner, and added a marketplace description.
- I created the skeleton: hooks/hooks.json (six events, all calling `bin/nsit hook <Event>`), a stub `bin/nsit` CLI, and three placeholder skills (learn, rules, forget).
- `claude plugin validate --strict` passes for both the plugin and the marketplace. `./check` has one FAIL, the README, which stays the brief until Phase 3 as planned.

**Files changed:** notes/hooks-api.md, notes/plan-deltas.md, .claude-plugin/marketplace.json, solution/.claude-plugin/plugin.json, solution/hooks/hooks.json, solution/bin/nsit, solution/skills/{learn,rules,forget}/SKILL.md, PLAN.md (added to git as written)

**Where it stands:** Phase 0 done and committed. Next is Phase 1 step 1, the eval harness.
