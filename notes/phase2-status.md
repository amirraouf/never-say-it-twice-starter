# Phase 2 status (extensions)

Written 2026-12-08. All work is on the `extras` branch.

## Built

| Extension | Where | Evidence |
|---|---|---|
| Rule map (`/nsit:map`): one offline HTML page, scope → rule → command check → end condition, history on click | `solution/nsit/graph.py`, `skills/map/` | scenario `map`; 2 unit tests; screenshots checked in light, dark and phone width |
| Failures hidden by a pipe (`make test 2>&1 \| tail`) are learned from | `failures.hidden_failure` | job4 3/3 after the fix (it was 0/3 the run that found it); 2 unit tests |
| A command that keeps failing (2 sessions, never fixed) becomes an instruction | `failures.keeps_failing` | scenario `ext_keeps_failing` 3/3; 2 unit tests |
| Rules that never come up (10 sessions) are offered for retirement | `solution/nsit/usage.py`, InstructionsLoaded hook | scenario `ext_idle` 3/3; 3 unit tests |

Full suite after the last change: all 13 scenarios pass (1 run each), and 44 unit tests pass on Python 3.15
and 3.9. The extras demo rehearsal (`demo/dryrun.py extras`) ran 4 of 4 scenes with 0 problems.

## Not built, and why

- **Graph UI v2 (editing in the map).** Editing from a browser page needs a local server. That would break
  the README's promise of no sockets and no network, which judges read before running anything. The map
  names the commands instead (`/nsit:forget <id>`).
- **Global index and org/cluster rules.** These were left for time. A judge's project has an unknown
  remote, so the feature would hardly show in the final round, and it would be the first thing nsit writes
  outside the project.
- **Back a rule with a check.** Not started.

## Test fixes made along the way

- job3: in some runs Claude itself listed `.claude/` and read the api rule while working in web/. The plugin
  never loaded it there (`InstructionsLoaded` shows that). The check now fails only if the rule text reaches
  the session before Claude's own first command that touches `.claude/`.
- job4: the precondition accepts a failure that shows only in the output, behind a pipe.
