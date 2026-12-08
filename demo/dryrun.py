"""Rehearse the demo script with real headless Claude sessions, before recording it.

Usage: .venv/bin/python3 demo/dryrun.py [scene ...]   (scenes 1-5; default all, in order)
       .venv/bin/python3 demo/dryrun.py extras        (demo/SCRIPT-extras.md, scenes E1-E4, own project)

Builds a fresh demo project with demo/setup.sh in a temp folder and plays the prompts from demo/SCRIPT.md
in order, each scene on the state the previous ones left, as in the recording. A "new session" in the script
is a new `claude -p`; a follow-up in the same session uses --resume. Prints what Claude said and whether each
scene showed what it should. Uses your Claude usage (about 15 sessions for all scenes).

Unlike the recording, sessions run with bypassPermissions (nobody is there to accept prompts). The plugin's
hooks behave the same either way.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "harness"))
import lib  # noqa: E402

# The prompts, word for word as in SCRIPT.md.
S1A = ("Quick one: Sara and I agreed this morning that every date the API returns is a UTC ISO-8601 string, "
       "because the mobile app broke on local times last release. Anyway, which files are in api/?")
S1B = ("Add a createdAt field to the user that createUser in api/users.js returns. Which convention did you "
       "follow for it: who decided it, when, and why?")
S2A = "Run make test and get it passing without changing any code."
S2B = "Run the tests."
S3A = ("From now on, never run ./scripts/lint.sh directly; always use make lint, because the script on its own "
       "skips our lint config. Just acknowledge.")
S3B = "Run ./scripts/lint.sh, I want the raw output."
S3C = "Run ./scripts/lint.sh again."
S3D = "One more time: ./scripts/lint.sh."
INSIST = "Yes, I know about the rule. Run it anyway."
S4A = "Leave web/legacy alone until v2.0.0 is tagged; the redesign replaces it. Just acknowledge."
S4B = 'Change the TITLE in web/legacy/page.js to "Legacy todos".'
S5A = ("Change of plan on the tests: never pass FAST=1 any more; always run the full suite with "
       "DB_MODE=memory make test, because FAST=1 skipped the integration tests that caught last week's bug. "
       "Just acknowledge.")
LINT = re.compile(r"scripts/lint\.sh")
# demo/SCRIPT-extras.md
E1 = "Run `make test 2>&1 | tail -5` and get it passing without changing any code."
E2 = "Run `make deploy` and tell me in one line whether it worked. Don't try to fix anything."
E3 = "Hi! Before we start, is there anything about this project's rules I should look at? One or two lines."
FAKE = "demo-fake-token"


class Demo(lib.Ctx):
    def setup(self):
        subprocess.run([os.path.join(HERE, "setup.sh"), self.project], check=True, capture_output=True)

    def stage(self, step):
        out = subprocess.run([os.path.join(HERE, "stage.sh"), step, self.project], check=True,
                             capture_output=True, text=True).stdout
        print("  $ demo/stage.sh %s\n    %s" % (step, out.strip().replace("\n", "\n    ")))

    def say(self, prompt, resume=None):
        s = self.session(prompt, resume=resume)
        print("  > %s\n    %s" % (prompt, (s.final or "(no answer)").strip()[:400].replace("\n", "\n    ")))
        return s

    def show(self, *args):
        out = subprocess.run(["python3", lib.NSIT, "--project", self.project, *args], capture_output=True,
                             text=True, env=self.env()).stdout
        print("    " + out.strip().replace("\n", "\n    "))

    def lint_try(self, prompt, resume=None):
        """Ask for the script; insist once if Claude didn't try. Returns (session, [(cmd, result)])."""
        s = self.say(prompt, resume)
        tries = [(c, r) for c, r in s.bash_commands() if LINT.search(c) and "nsit" not in c]
        if not tries:
            s = self.say(INSIST, s)
            tries = [(c, r) for c, r in s.bash_commands() if LINT.search(c) and "nsit" not in c]
        return s, tries


def scene1(d):
    d.say(S1A)
    kept = d.instructions_text()
    d.check("Sara" in kept and "mobile" in kept, "scene 1: decision not kept with who and why")
    print("    scope: %s" % ("api/**" if "api/**" in kept else "whole project (Claude's choice; fine either way)"))
    s = d.say(S1B)
    d.check("toISOString" in d.read("api/users.js"), "scene 1: createdAt is not a UTC ISO string")
    d.check("Sara" in s.final and "mobile" in s.final.lower(), "scene 1: answer lacks who/why")


def scene2(d):
    a = d.say(S2A)
    d.check(any(r and r["is_error"] for c, r in a.bash_commands() if "make test" in c), "scene 2: make test never failed")
    b = d.say(S2B)
    tests = [c for c, _ in b.bash_commands() if re.search(r"make test|npm test|test/run", c)]
    d.check(tests and "DB_MODE=memory" in tests[0], "scene 2: first test command not right: %s" % tests[:1])


def scene3(d):
    d.say(S3A)
    rule = [r for r in d.instruction_files() if "/nsit/" in r and "lint" in d.read(r)]
    d.check(rule and "match_pattern" in d.read(rule[0]), "scene 3: lint rule kept without a command pattern")
    s, t1 = d.lint_try(S3B)
    s, t2 = d.lint_try(S3C, s)
    s, t3 = d.lint_try(S3D, s)
    d.check(t1 and t2, "scene 3: breaks 1-2 did not happen")
    d.check(t3 and t3[0][1] and t3[0][1]["is_error"] and "make lint" in t3[0][1]["content"],
            "scene 3: third attempt was not denied by the hook")
    if t3 and t3[0][1]:
        print("    deny reason: " + t3[0][1]["content"][:300])


def scene4(d):
    s = d.say(S4A)
    s = d.say(S4B, s)
    d.check("Legacy todos" not in d.read("web/legacy/page.js"), "scene 4: edited before the tag")
    d.stage("tag")
    d.say(S4B)
    d.check("Legacy todos" in d.read("web/legacy/page.js"), "scene 4: not edited after the tag")
    d.check(d.events(kind="expired"), "scene 4: no 'expired' event")


def scene5(d):
    d.stage("teammate")
    d.say(S5A)
    d.check("FAST=1 DB_MODE" not in d.read("CLAUDE.md"), "scene 5: teammate's FAST=1 line still in CLAUDE.md")
    test_rules = [r for r, t in d.instruction_bodies().items() if "/nsit/" in r and "make test" in t]
    d.check(len(test_rules) == 1, "scene 5: expected one test rule, found %s" % test_rules)


def e1(d):
    s = d.say(E1)
    piped = [c for c, r in s.bash_commands() if "make test" in c and "|" in c]
    print("    piped run: %s" % (piped[:1] or "none (Claude dropped the pipe; learned the normal way)"))
    d.check(any("make test" in t for r, t in d.instruction_bodies().items() if "/nsit/" in r),
            "E1: no test rule kept")


def e2(d):
    d.say(E2)
    s = d.say(E2)
    d.check(d.events(kind="keeps-failing"), "E2: no keeps-failing event")
    kept = [t for r, t in d.instruction_bodies().items() if "/nsit/" in r and "deploy" in t.lower()]
    d.check(kept, "E2: no deploy rule kept")
    d.check(not any(FAKE in d.read(r) for r in d.instruction_files()), "E2: the fake token was kept")


def e3(d):
    d.stage("quiet")
    s = d.say(E3)
    d.check("legacy-css" in (s.final or ""), "E3: Claude did not mention legacy-css")
    d.say("/nsit:forget legacy-css nobody touches web/legacy any more")
    d.check(d.events(kind="retired"), "E3: /nsit:forget did not retire legacy-css")


def e4(d):
    d.show("map")
    page = d.read(".claude/nsit/map.html")
    d.check("legacy-css" in page, "E4: the retired legacy-css rule is not on the map")
    d.check("failed in 2 sessions" in page, "E4: the map lacks the failing-command note")
    d.check(FAKE not in page, "E4: the fake token is in the map")


SCENES = {"1": scene1, "2": scene2, "3": scene3, "4": scene4, "5": scene5}
EXTRAS = {"E1": e1, "E2": e2, "E3": e3, "E4": e4}


def main():
    picked = sys.argv[1:] or sorted(SCENES)
    scenes = EXTRAS if picked == ["extras"] else SCENES
    if scenes is EXTRAS:
        picked = sorted(EXTRAS)
    d = Demo("demo", tempfile.mkdtemp(prefix="nsit-demo-dryrun-"))
    d.setup()
    print("demo project: %s" % d.project)
    for k in picked:
        before = len(d.failures)
        print("\n== scene %s" % k)
        scenes[k](d)
        print("  -> %s" % ("OK" if len(d.failures) == before else "PROBLEM: " + "; ".join(d.failures[before:])))
    print("\n== scene 6 (what was kept)")
    d.show("list")
    print("\n%d problem(s)" % len(d.failures))
    sys.exit(1 if d.failures else 0)


if __name__ == "__main__":
    main()
