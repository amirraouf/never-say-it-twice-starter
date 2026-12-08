# Submission questions

**Their words:** "Submission questions" [pasted: the organizers' three submission questions (plugin folder, does ./check pass, does the plugin call a model or the network), about 15 lines]

**What I did:**
- I ran `./check`. It has 1 FAIL: README.md is still the challenge brief. Everything else passes (validate, contents, 14 worklog entries, no secrets, worklog holds nothing private).
- I searched `solution/` for network or model calls. There are none. The only subprocess calls are local `git` (rev-parse, merge-base, log, ls-files, config user.name). No fetch, no HTTP, no model API.
- I drafted answers for the form. I submitted nothing and changed no code.

**Files changed:** this entry only.

**Where it stands:** Not ready to submit. The README must be replaced (Phase 3) so that `./check` passes; then they can answer "yes".
