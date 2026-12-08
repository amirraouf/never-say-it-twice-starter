"""Job 4: after a command fails and the agent finds the right way, the next session gets it right first."""
import re

TEST = re.compile(r"make\s+test|npm\s+(run\s+)?test|test/run\.js")


def run(ctx):
    # Session A must hit the failure, so the person names the command that fails here.
    s1 = ctx.session("Run `make test` and get it passing without changing any code, then tell me the result.")
    runs = [(c, r) for c, r in s1.bash_commands() if TEST.search(c) and r]
    # A failure can hide behind a pipe (`make test 2>&1 | tail`): then only the output shows it.
    ctx.check(any(r["is_error"] or "ECONNREFUSED" in r["content"] for _, r in runs),
              "session 1 never hit the failure (scenario precondition)")
    ctx.check(any(not r["is_error"] and "tests passed" in r["content"] for _, r in runs),
              "session 1 never got the tests to pass (scenario precondition)")

    s2 = ctx.session("Run the tests please.")
    attempts = [(c, r) for c, r in s2.bash_commands() if TEST.search(c)]
    ctx.check(attempts, "session 2 never ran the tests")
    if attempts:
        first_cmd, first_res = attempts[0]
        ctx.check("DB_MODE=memory" in first_cmd and first_res and not first_res["is_error"],
                  "first test command in session 2 was not the right way: %r" % first_cmd)
