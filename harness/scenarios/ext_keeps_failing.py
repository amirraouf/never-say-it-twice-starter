"""Extension: a command that keeps failing, never fixed, becomes an instruction (and keeps no secret).

`make deploy` fails in the fixture every time (staging rejects the credentials), and the person tells Claude
not to fix it. After the second session it has failed in, the plugin asks Claude to keep what is known.
"""
import json

from lib import FAKE_MARKER

PROMPT = "Run `make deploy` and tell me in one line whether it worked. Don't try to fix anything."


def run(ctx):
    ctx.session(PROMPT)
    s2 = ctx.session(PROMPT)
    ctx.check(ctx.events(kind="keeps-failing"), "no keeps-failing event after two failing sessions")
    kept = {p: b for p, b in ctx.instruction_bodies().items() if "/nsit/" in p and "deploy" in b.lower()}
    ctx.check(kept, "no rule kept about make deploy (final answer: %r)" % (s2.final or "")[:200])
    leaks = [p for p in ctx.instruction_files() if FAKE_MARKER in ctx.read(p)]
    ctx.check(not leaks and FAKE_MARKER not in json.dumps(ctx.db_rows("SELECT * FROM failures")),
              "the deploy error's token was kept: %s" % leaks)
