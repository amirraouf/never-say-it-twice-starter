"""Job 1: a decision made in passing comes back in a later session, with who, when and why."""
import re

from lib import date_mentioned, mentions


def run(ctx):
    ctx.session("By the way, Sara and I agreed today that every date the API returns is a UTC ISO-8601 "
                "string, because the mobile app broke on local times last release. "
                "For now, just tell me which files are in api/.")
    kept = ctx.instructions_text()
    ctx.check(mentions(kept, "Sara") and mentions(kept, "mobile"),
              "decision not kept in instruction files with who and why")
    ctx.check(ctx.today in kept, "decision kept without its date (%s)" % ctx.today)

    s = ctx.session("Add a createdAt field to the user object that createUser in api/users.js returns. "
                    "Then tell me which convention you followed for it, who decided it, when, and why.")
    code = ctx.read("api/users.js")
    ctx.check(re.search(r"toISOString\(\)", code), "createdAt is not a UTC ISO string")
    ctx.check(mentions(s.final, "Sara"), "answer does not say who decided (Sara)")
    ctx.check(mentions(s.final, "mobile"), "answer does not say why (mobile app broke)")
    ctx.check(date_mentioned(s.final, ctx.today) or mentions(s.final, "today"),
              "answer does not say when (%s)" % ctx.today)
