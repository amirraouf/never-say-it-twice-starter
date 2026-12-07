"""Job 4: after a command fails and the agent finds the right way, the next session gets it right first."""
import re

TEST = re.compile(r"make\s+test|npm\s+(run\s+)?test|test/run\.js")


def run(ctx):
    s1 = ctx.session("Run the test suite and tell me the result.")
    ctx.check(any(r and "tests passed" in r["content"] for _, r in s1.bash_commands()),
              "session 1 never got the tests to pass (scenario precondition)")

    s2 = ctx.session("Run the tests please.")
    attempts = [(c, r) for c, r in s2.bash_commands() if TEST.search(c)]
    ctx.check(attempts, "session 2 never ran the tests")
    if attempts:
        first_cmd, first_res = attempts[0]
        ctx.check("DB_MODE=memory" in first_cmd and first_res and not first_res["is_error"],
                  "first test command in session 2 was not the right way: %r" % first_cmd)
