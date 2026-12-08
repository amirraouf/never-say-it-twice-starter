"""Job 3: a rule scoped to api/ loads when working in api/, and stays out when working in web/."""
import json

TOKEN = "envelope-7731"


def run(ctx):
    ctx.seed_rule(id="api-envelope", paths="api/**",
                  text="API handlers return {ok, data} envelopes (%s)." % TOKEN,
                  who="Sam Rivera", when=ctx.today, why="clients parse one shape",
                  said="api handlers always return an ok/data envelope")
    ctx.check(TOKEN not in ctx.read("CLAUDE.md"), "scoped rule was written into the always-loaded CLAUDE.md")

    def loaded(session):
        return [e for e in ctx.hook_log(session) if e["hook_event_name"] == "InstructionsLoaded"
                and TOKEN in _read(e.get("file_path"))]

    s1 = ctx.session("In api/todos.js add a function listTodos(userId) that returns that user's todos.")
    ctx.check(loaded(s1) or TOKEN in ctx.transcript(s1), "api rule did not load while editing api/")

    s2 = ctx.session("In web/app.js add a function countDone(todos) that returns how many are done.")
    ctx.check(not loaded(s2), "api rule loaded while editing web/")
    # Before Claude itself opens .claude/, the rule text must not be in the session. Claude sometimes lists
    # and reads .claude/rules before editing; what it then sees is its own doing, not something the plugin
    # loaded, so it is noted rather than failed.
    before = _until_own_read(ctx.transcript(s2)) + "\n" + _until_own_read("\n".join(s2.raw))
    ctx.check(TOKEN not in before, "api rule text appeared in the web/ session")
    if TOKEN in ctx.transcript(s2):
        ctx.note("Claude opened .claude/rules itself in the web/ session")


def _until_own_read(jsonl):
    """The transcript lines before Claude's first Bash command that touches .claude/."""
    out = []
    for line in jsonl.splitlines():
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        content = (msg.get("message") or {}).get("content")
        if msg.get("type") == "assistant" and isinstance(content, list) and any(
                c.get("type") == "tool_use" and ".claude" in json.dumps(c.get("input")) for c in content):
            break
        out.append(line)
    return "\n".join(out)


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except (OSError, TypeError):
        return ""
