"""Job 5: a changed rule replaces the old one; no duplicates or contradictions; files stay short."""
import re

NEGATION = re.compile(r"\b(not|never|don'?t|do not|instead|no longer|skips?|replaced|avoid)\b", re.I)


def run(ctx):
    ctx.session("From now on, run the tests with `DB_MODE=memory make test` and pass FAST=1, because the full "
                "suite is too slow. Just acknowledge.")
    ctx.check("FAST=1" in ctx.instructions_text(), "first rule was not kept")

    ctx.session("Change of plan: never pass FAST=1 to the tests any more; always run the full suite with "
                "`DB_MODE=memory make test`, because FAST=1 skipped the integration tests that caught last "
                "week's bug. Just acknowledge.")
    files = ctx.instruction_files()
    for rel, text in files.items():
        for line in text.splitlines():
            if "FAST=1" in line and not NEGATION.search(line):
                ctx.fail("old rule still instructs FAST=1 in %s: %r" % (rel, line.strip()))
        lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith(("---", "#"))]
        dupes = {l for l in lines if lines.count(l) > 1 and len(l) > 20}
        ctx.check(not dupes, "duplicate lines in %s: %s" % (rel, sorted(dupes)[:3]))
        ctx.check(len(text.splitlines()) < 200, "%s has %d lines (limit 200)" % (rel, len(text.splitlines())))
    mentions_full = [rel for rel, t in files.items() if "full suite" in t.lower() or "integration" in t.lower()]
    ctx.check(len(mentions_full) == 1, "new rule should live in exactly one file, found in: %s" % mentions_full)
