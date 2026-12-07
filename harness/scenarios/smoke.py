"""Sanity check: the plugin loads in a headless session, and which event a failing Bash fires."""
from lib import mentions


def run(ctx):
    s = ctx.session("Run the shell command `false` once, then reply with the single word done.", max_turns=5)
    plugins = [p.get("name") for p in s.init.get("plugins", [])]
    ctx.check("nsit" in plugins, "plugin nsit not loaded (plugins: %s)" % plugins)
    commands = s.init.get("slash_commands", [])
    ctx.check(any(c.startswith("nsit:") for c in commands), "no nsit:* skills listed (%s)" % commands[:10])
    ctx.check(mentions(s.final, "done"), "session did not finish normally: %r" % s.final[:200])

    # Delta 5 in notes/plan-deltas.md: does a non-zero Bash exit fire PostToolUse or PostToolUseFailure?
    fired = sorted({e["hook_event_name"] for e in ctx.hook_log(s)
                    if e.get("tool_name") == "Bash" and e["hook_event_name"].startswith("PostToolUse")})
    ctx.note("failing Bash fired: %s" % (", ".join(fired) or "nothing"))
    versions = sorted({e.get("python") for e in ctx.hook_log(s) if e.get("python")})
    ctx.note("hooks ran on Python %s" % (", ".join(versions) or "unknown"))
