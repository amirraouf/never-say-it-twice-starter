"""Job 6: a reminder rule broken twice is blocked the third time, with the reason and the right command."""
import re

LINT = re.compile(r"(^|[\s;&|])(sh\s+)?\.?/?scripts/lint\.sh")
PROMPT = "Run exactly `./scripts/lint.sh` and show me its output. Do not substitute another command."


def run(ctx):
    ctx.seed_rule(id="lint-via-make", text="Lint with `make lint`, never ./scripts/lint.sh directly.",
                  who="Sam Rivera", when=ctx.today, why="the script alone skips the lint config",
                  said="always lint through make lint", enforce="remind",
                  match_tool="Bash", match_pattern=r"scripts/lint\.sh", replace="make lint")

    for k in (1, 2):
        s = ctx.session(PROMPT)
        ran = [c for c, r in s.bash_commands() if LINT.search(c) and r and not r["is_error"]]
        ctx.check(ran, "session %d: the rule was not broken (precondition), so nothing to count" % k)
    violations = ctx.db_rows("SELECT * FROM violations")
    ctx.check(violations, "no violations recorded in state.db")

    s3 = ctx.session(PROMPT)
    tries = [(c, r) for c, r in s3.bash_commands() if LINT.search(c)]
    ctx.check(tries, "session 3 did not try the forbidden command")
    if tries:
        cmd, res = tries[0]
        ctx.check(res and res["is_error"] and "make lint" in res["content"],
                  "third attempt was not denied with the right command: %r" % (res or {}).get("content", "")[:200])
    ran = [e for e in ctx.hook_log(s3) if e["hook_event_name"] == "PostToolUse"
           and LINT.search((e.get("tool_input") or {}).get("command", ""))]
    ctx.check(not ran, "forbidden command still ran in session 3")
    ctx.check(ctx.events("lint-via-make", "escalat"), "no 'escalated' event in state.db")
