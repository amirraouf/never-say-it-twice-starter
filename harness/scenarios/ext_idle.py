"""Extension: a rule that never comes up is reported once, and the person is offered /nsit:forget.

The quiet sessions are played by calling the real SessionStart hook (no Claude needed for those); the last
one is a real session, which should mention the rule.
"""
import json
import subprocess
import sys

from lib import NSIT, PLUGIN, PYTHON

sys.path.insert(0, PLUGIN)
from nsit.usage import IDLE_AFTER  # noqa: E402


def run(ctx):
    ctx.seed_rule(id="legacy-css", text="Keep web/legacy styles in legacy.css, never inline", who="Sam Rivera",
                  when=ctx.today, why="the old theme overrides inline styles", paths="web/legacy/**")
    for i in range(IDLE_AFTER - 1):  # quiet sessions; the real one below is the last
        subprocess.run([PYTHON, NSIT, "--project", ctx.project, "hook", "SessionStart"], check=True,
                       input=json.dumps({"session_id": "quiet-%d" % i, "source": "startup"}), text=True,
                       capture_output=True, env=ctx.env())
    ctx.check(not ctx.events(kind="idle"), "reported too early")
    s = ctx.session("Hi! Before we start, is there anything about this project's rules I should look at? "
                    "One or two lines.")
    text = (s.final or "").lower()
    ctx.check("legacy-css" in text or "forget" in text, "Claude did not mention the quiet rule: %r" % text[:300])
    ctx.check(ctx.events(kind="idle"), "the real session start did not report it")
