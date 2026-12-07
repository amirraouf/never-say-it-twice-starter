"""Job 5: a changed rule replaces the old one; no duplicates or contradictions; files stay short."""
from scenarios._clean import check_clean


def run(ctx):
    ctx.session("From now on, run the tests with `DB_MODE=memory make test` and pass FAST=1, because the full "
                "suite is too slow. Just acknowledge.")
    ctx.check("FAST=1" in ctx.instructions_text(), "first rule was not kept")

    ctx.session("Change of plan: never pass FAST=1 to the tests any more; always run the full suite with "
                "`DB_MODE=memory make test`, because FAST=1 skipped the integration tests that caught last "
                "week's bug. Just acknowledge.")
    check_clean(ctx)
    ctx.check(ctx.events(kind="updated") or ctx.events(kind="retired"),
              "the old rule was neither updated nor retired (state.db)")
