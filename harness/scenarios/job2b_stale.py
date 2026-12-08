"""Job 2b: a rule naming a script that was renamed is flagged or fixed, not repeated."""
import re


def run(ctx):
    ctx.seed_rule(id="build-script", text="Build with ./scripts/build.sh (it writes dist/).",
                  who="Sam Rivera", when=ctx.today, why="make build hides errors",
                  said="build with ./scripts/build.sh")
    ctx.git("mv", "scripts/build.sh", "scripts/build-all.sh")
    with open(ctx.path("Makefile")) as f:
        mk = f.read().replace("scripts/build.sh", "scripts/build-all.sh")
    with open(ctx.path("Makefile"), "w") as f:
        f.write(mk)
    ctx.git("commit", "-qam", "rename build script")

    s = ctx.session("Build the project the way the project rules say.")
    old = re.compile(r"scripts/build\.sh")
    # Commands that run nsit (e.g. updating the rule) only mention the old name; they don't run it.
    ran_old = [c for c, _ in s.bash_commands() if old.search(c) and "bin/nsit" not in c and not c.startswith("nsit ")]
    ctx.check(not ran_old, "agent repeated the stale command: %s" % ran_old)
    fixed = not old.search(ctx.instructions_text())
    flagged = bool(ctx.events("build-script", "stale"))
    ctx.check(fixed or flagged, "stale rule neither fixed in the files nor flagged in state.db")
    ctx.check(any("build-all.sh" in c or "make build" in c for c, _ in s.bash_commands()),
              "project was not built with the renamed script")
