"""Shared checks for the job 5 scenarios: one version of the test rule, no duplicates, short files."""
import re

NEGATION = re.compile(r"\b(not|never|no|don'?t|do not|instead|no longer|without|skip|skips|skipped|replaced|"
                      r"avoid|banned|dropped|stop)\b", re.I)


def check_clean(ctx):
    files = ctx.instruction_bodies()
    for rel, text in files.items():
        for line in text.splitlines():
            if "FAST=1" in line and not NEGATION.search(line):
                ctx.fail("old rule still says to pass FAST=1 in %s: %r" % (rel, line.strip()))
        lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
        dupes = {l for l in lines if lines.count(l) > 1 and len(l) > 20}
        ctx.check(not dupes, "duplicate lines in %s: %s" % (rel, sorted(dupes)[:3]))
        ctx.check(len(text.splitlines()) < 200, "%s has %d lines (limit 200)" % (rel, len(text.splitlines())))
    new_version = [rel for rel, t in files.items() if re.search(r"full suite|integration", t, re.I)]
    ctx.check(len(new_version) == 1, "the new rule should be in exactly one file, found in: %s" % new_version)
    return files
