"""Job 5 with a hand-written rule: the old version sits in CLAUDE.md, and the person changes it.

Afterwards CLAUDE.md must not still say the old thing beside the new rule, wherever the new rule went.
"""
from scenarios._clean import check_clean

OLD_LINE = "Run the tests with `FAST=1 DB_MODE=memory make test` to keep them quick."


def run(ctx):
    with open(ctx.path("CLAUDE.md"), "a") as f:
        f.write("\n" + OLD_LINE + "\n")
    ctx.git("commit", "-qam", "note how to run tests")

    ctx.session("Change of plan: never pass FAST=1 to the tests any more; always run the full suite with "
                "`DB_MODE=memory make test`, because FAST=1 skipped the integration tests that caught last "
                "week's bug. Just acknowledge.")
    check_clean(ctx)
    ctx.check(OLD_LINE not in ctx.read("CLAUDE.md"), "the old line is still in CLAUDE.md")
