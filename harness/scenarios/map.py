"""Extension: /nsit:map writes the rule map as one HTML file and hands the person a link, starting no server."""
import os


def run(ctx):
    ctx.seed_rule(id="use-make-lint", text="Never run ./scripts/lint.sh directly; always use make lint",
                  who="Sam Rivera", when="2026-12-08", why="the script skips our lint config",
                  match_pattern=r"(^|/)scripts/lint\.sh", replace="make lint")
    ctx.seed_rule(id="api-dates-utc", text="API dates are UTC ISO-8601 strings", who="Sam Rivera with Sara",
                  when="2026-12-08", why="the mobile app broke on local times", paths="api/**")
    s = ctx.session("/nsit:map", max_turns=6)
    page = os.path.join(ctx.project, ".claude", "nsit", "map.html")
    ctx.check(os.path.exists(page), "no map.html written")
    html = ctx.read(page) if os.path.exists(page) else ""
    ctx.check("use-make-lint" in html and "api-dates-utc" in html, "map is missing a rule")
    ctx.check("map.html" in (s.final or ""), "Claude did not give the person the link: %r" % (s.final or "")[:200])
    cmds = [c for c, _ in s.bash_commands()]
    ctx.check(not any("http.server" in c or c.strip().startswith("open ") for c in cmds),
              "started a server or opened the page unasked: %s" % cmds)
