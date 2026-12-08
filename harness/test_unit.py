"""Fast offline tests for the plugin's deterministic core. Run: python3 -m unittest harness/test_unit.py

They call the hook handlers directly with hook-shaped input, so no Claude session is needed.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "solution"))

from nsit import capture, checks, cli, failures, graph, hooks, rules, topics, usage  # noqa: E402
from nsit.redact import redact  # noqa: E402
from nsit.store import Store  # noqa: E402


def read(path):
    with open(path) as f:
        return f.read()


def db(project, method, *args):
    """Call one Store method and close the database again."""
    store = Store(project)
    try:
        return getattr(store, method)(*args)
    finally:
        store.close()


def rows(project, sql):
    store = Store(project)
    try:
        return [dict(r) for r in store.con.execute(sql)]
    finally:
        store.close()


def sh(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


class Project(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="nsit-unit-")
        shutil.copytree(os.path.join(HERE, "fixture"), self.dir, dirs_exist_ok=True)
        with open(os.path.join(self.dir, ".env"), "w") as f:
            f.write("API_TOKEN=unit-secret-value-123\n")
        sh(self.dir, "git", "init", "-q", "-b", "main")
        sh(self.dir, "git", "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        sh(self.dir, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def nsit(self, *args):
        cli.main(["--project", self.dir, *args])

    def hook(self, event, **data):
        data.setdefault("cwd", self.dir)
        os.environ["CLAUDE_PROJECT_DIR"] = self.dir
        try:
            return hooks.HANDLERS[event](data)
        finally:
            del os.environ["CLAUDE_PROJECT_DIR"]

    def bash(self, event, command):
        return self.hook(event, tool_name="Bash", tool_input={"command": command})


class RuleFiles(Project):
    def test_roundtrip_keeps_fields_and_paths(self):
        self.nsit("add", "--id", "api-envelope", "--text", 'Return {ok, data} "envelopes".', "--who", "Sam",
                  "--when", "2026-12-07", "--why", "clients: one shape", "--paths", "api/**",
                  "--match-pattern", r"scripts/lint\.sh")
        r = rules.find(self.dir, "api-envelope")
        self.assertEqual(r.paths, ["api/**"])
        self.assertEqual(r.text, 'Return {ok, data} "envelopes".')
        self.assertEqual(r.match_pattern, r"scripts/lint\.sh")
        self.assertIn("(Sam, 2026-12-07: clients: one shape)", read(r.path))

    def test_add_refuses_duplicate_id(self):
        self.nsit("add", "--id", "x", "--text", "One.")
        with self.assertRaises(SystemExit):
            self.nsit("add", "--id", "x", "--text", "Two.")

    def test_secrets_redacted_before_write(self):
        url = "https://u:pw" + "@host.test"  # assembled so ./check doesn't flag this fake as a secret
        self.nsit("add", "--id", "deploy", "--text",
                  "Deploy with token unit-secret-value-123 to %s, API_KEY=abc12345" % url)
        text = read(rules.find(self.dir, "deploy").path)
        self.assertNotIn("unit-secret-value-123", text)
        self.assertNotIn("u:pw@", text)
        self.assertNotIn("abc12345", text)
        events = json.dumps(db(self.dir, "events"))
        self.assertNotIn("unit-secret-value-123", events)


class Matching(unittest.TestCase):
    rule = rules.Rule(id="lint", match_tool="Bash", match_pattern=r"scripts/lint\.sh")

    def test_runs_match(self):
        for cmd in ("./scripts/lint.sh", "sh scripts/lint.sh", "FOO=1 ./scripts/lint.sh", "make x && ./scripts/lint.sh"):
            self.assertTrue(checks.matches(self.rule, "Bash", cmd), cmd)

    def test_looking_does_not_match(self):
        for cmd in ("cat scripts/lint.sh", "grep x scripts/lint.sh", "make lint", "git log scripts/lint.sh",
                    'nsit add --match-pattern "scripts/lint\\.sh"'):
            self.assertFalse(checks.matches(self.rule, "Bash", cmd), cmd)

    def test_redact_leaves_ordinary_text(self):
        self.assertEqual(redact("3 tests PASSED: all good, keyboard=us"), "3 tests PASSED: all good, keyboard=us")
        self.assertEqual(redact("DB_PASSWORD=hunter22 x"), "DB_PASSWORD=[redacted] x")


class Job6Escalation(Project):
    def test_broken_twice_then_blocked(self):
        self.nsit("add", "--id", "lint-via-make", "--text", "Lint with `make lint`.", "--enforce", "remind",
                  "--match-tool", "Bash", "--match-pattern", r"scripts/lint\.sh", "--replace", "make lint")
        pre = self.bash("PreToolUse", "./scripts/lint.sh")
        self.assertIn("additionalContext", pre["hookSpecificOutput"])
        self.bash("PostToolUse", "./scripts/lint.sh")
        self.assertEqual(rules.find(self.dir, "lint-via-make").enforce, "remind")
        self.bash("PostToolUseFailure", "sh scripts/lint.sh")
        self.assertEqual(rules.find(self.dir, "lint-via-make").enforce, "block")
        deny = self.bash("PreToolUse", "./scripts/lint.sh")["hookSpecificOutput"]
        self.assertEqual(deny["permissionDecision"], "deny")
        self.assertIn("make lint", deny["permissionDecisionReason"])
        self.assertIsNone(self.bash("PreToolUse", "make lint"))
        kinds = [e["kind"] for e in db(self.dir, "events", "lint-via-make")]
        self.assertEqual(kinds, ["created", "violated", "escalated", "blocked"])


class Job2Expiry(Project):
    def test_tag_expiry(self):
        self.nsit("add", "--id", "legacy-freeze", "--text", "Leave web/legacy/ alone.",
                  "--expires-kind", "tag", "--expires-value", "v2.0.0")
        self.assertIsNone(self.hook("SessionStart"))
        self.assertIsNotNone(rules.find(self.dir, "legacy-freeze"))
        sh(self.dir, "git", "tag", "v2.0.0")
        out = self.hook("SessionStart")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("v2.0.0", out)
        self.assertIsNone(rules.find(self.dir, "legacy-freeze"))
        ev = db(self.dir, "events", "legacy-freeze", "expired")
        self.assertIn("v2.0.0", ev[0]["reason"])

    def test_date_expiry(self):
        self.nsit("add", "--id", "freeze", "--text", "No deploys.", "--expires-kind", "date",
                  "--expires-value", "2000-01-01")
        self.assertIn("2000-01-01", self.hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"])


class Job2Stale(Project):
    def test_renamed_script_is_fixed(self):
        self.nsit("add", "--id", "build-script", "--text", "Build with ./scripts/build.sh (it writes dist/).")
        sh(self.dir, "git", "mv", "scripts/build.sh", "scripts/build-all.sh")
        sh(self.dir, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "rename")
        out = self.hook("SessionStart")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("build-all.sh", out)
        self.assertIn("./scripts/build-all.sh", rules.find(self.dir, "build-script").text)
        self.assertTrue(db(self.dir, "events", "build-script", "stale-fixed"))
        self.assertIsNone(self.hook("SessionStart"))  # fixed once, quiet after

    def test_missing_make_target_is_flagged_once_per_prompt(self):
        self.nsit("add", "--id", "fast", "--text", "Run make test-fast before pushing.")
        self.assertIn("test-fast", self.hook("SessionStart")["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.hook("UserPromptSubmit"))  # already reported
        self.assertEqual(len(db(self.dir, "events", "fast", "stale")), 1)

    def test_paths_and_globs_not_flagged(self):
        self.nsit("add", "--id", "ok", "--text", "In api/** and web/legacy/ keep the v2.0.0 API; see https://x.test/a/b.")
        self.assertIsNone(self.hook("SessionStart"))


class Job1Capture(Project):
    def test_detects_decisions(self):
        for prompt in ("By the way, Sara and I agreed today that every date is UTC",
                       "From now on, run the tests with FAST=1",
                       "Change of plan: never pass FAST=1 to the tests any more",
                       "leave web/legacy alone until v2.0.0 is tagged",
                       "no, use pnpm here"):
            self.assertTrue(capture.detect(prompt), prompt)

    def test_ignores_plain_requests(self):
        for prompt in ("Run the tests please.", "Add a createdAt field to createUser.",
                       "/nsit:learn always use pnpm", "What does api/users.js do?"):
            self.assertIsNone(capture.detect(prompt), prompt)

    def test_prompt_nudges_then_stop_reminds_once(self):
        out = self.hook("UserPromptSubmit", session_id="s1", prompt="From now on, always use make lint")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("nsit:learn", ctx)
        self.assertIn("today is", ctx)
        stop = self.hook("Stop", session_id="s1", stop_hook_active=False)
        self.assertEqual(stop["decision"], "block")
        self.assertIsNone(self.hook("Stop", session_id="s1", stop_hook_active=False))  # only once

    def test_no_stop_reminder_once_recorded(self):
        self.hook("UserPromptSubmit", session_id="s2", prompt="We agreed to use pnpm")
        self.nsit("add", "--id", "pnpm", "--text", "Use pnpm.")
        self.assertIsNone(self.hook("Stop", session_id="s2", stop_hook_active=False))

    def test_stop_quiet_without_state(self):
        self.assertIsNone(self.hook("Stop", session_id="s3", stop_hook_active=False))


class Job4Failures(Project):
    ERR = ("node:internal/modules/cjs/loader:1\n  throw err;\nError: connect ECONNREFUSED 127.0.0.1:5432\n"
           "    at Object.connect (api/db.js:7:15)\nmake: *** [test] Error 1")

    def fail(self, cmd, error=None, sid="s1"):
        return self.hook("PostToolUseFailure", session_id=sid, tool_name="Bash", tool_input={"command": cmd},
                         error=error or self.ERR)

    def ok(self, cmd, sid="s1"):
        return self.hook("PostToolUse", session_id=sid, tool_name="Bash", tool_input={"command": cmd},
                         tool_response={"stdout": "3 tests passed"})

    def test_same_task(self):
        self.assertTrue(failures.same_task("make test", "DB_MODE=memory make test"))
        self.assertTrue(failures.same_task("npm test", "npm test -- --runInBand"))
        self.assertFalse(failures.same_task("make test", "make test"))
        self.assertFalse(failures.same_task("make test", "ls api"))
        self.assertFalse(failures.same_task("git push", "git status"))

    def test_summary_picks_the_error_line(self):
        self.assertEqual(failures.summary(self.ERR), "Error: connect ECONNREFUSED 127.0.0.1:5432")

    def test_fail_then_fix_is_learned(self):
        self.assertIsNone(self.fail("make test"))
        self.assertIsNone(self.ok("ls test"))  # unrelated success: nothing
        note = self.ok("DB_MODE=memory make test")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("ECONNREFUSED", note)
        self.assertIn("DB_MODE=memory make test", note)
        stop = self.hook("Stop", session_id="s1", stop_hook_active=False)
        self.assertIn("after a failure", stop["reason"])
        row = rows(self.dir, "SELECT * FROM failures")[0]
        self.assertEqual(row["resolved_by"], "DB_MODE=memory make test")

    def test_other_session_failures_not_mixed(self):
        self.fail("make test", sid="a")
        self.assertIsNone(self.ok("DB_MODE=memory make test", sid="b"))

    def test_failure_error_is_redacted(self):
        self.fail("./scripts/deploy.sh", "deploy failed: API_TOKEN=unit-secret-value-123 rejected (401)")
        dump = json.dumps(rows(self.dir, "SELECT * FROM failures"))
        self.assertNotIn("unit-secret-value-123", dump)


    def test_failure_hidden_by_a_pipe_is_learned(self):
        piped = "cat Makefile && make test 2>&1 | tail -40"
        self.hook("PostToolUse", session_id="s1", tool_name="Bash", tool_input={"command": piped},
                  tool_response={"stdout": "test:\n\tnode test/run.js\n" + self.ERR, "stderr": ""})
        self.assertEqual([f["command"] for f in db(self.dir, "open_failures", "s1")], ["make test"])
        note = self.ok("DB_MODE=memory make test 2>&1 | tail -5")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("`make test` failed", note)

    def test_hidden_failure_needs_clear_signs(self):
        err = "Error: connect ECONNREFUSED 127.0.0.1:5432"
        self.assertIsNone(failures.hidden_failure("make test | tail", "3 tests passed, 0 failed"))
        self.assertIsNone(failures.hidden_failure("grep -rn Error src | head", err))  # only looking
        self.assertIsNone(failures.hidden_failure("make build && make test | tail", err))  # which one failed?
        self.assertIsNone(failures.hidden_failure("make test", err))  # no pipe: the exit code tells
        self.assertEqual(failures.hidden_failure("npm test 2>&1 | head -20", "2 tests failed"), "npm test")


class Job4Fixes(Project):
    REAL = ("Exit code 2\n\n> todo-service@1.0.0 test\n> make test\n\n"
            "/private/var/folders/xy/T/nsit-job4_failure-h76d/project/api/db.js:9\n  throw err;\n  ^\n\n"
            "Error: connect ECONNREFUSED 127.0.0.1:5432\n    at Object.connect (/private/var/folders/xy/db.js:7:15)")

    def test_summary_skips_paths_and_names_the_error(self):
        self.assertEqual(failures.summary(self.REAL), "Error: connect ECONNREFUSED 127.0.0.1:5432")
        self.assertEqual(failures.summary("cat: /home/someone/work/app/x.txt: No such file", "/home/someone/work/app"),
                         "cat: x.txt: No such file")

    def test_pattern_sees_env_assignments(self):
        r = rules.Rule(id="t", match_tool="Bash", match_pattern=r"^node test/run\.js$")
        self.assertTrue(checks.matches(r, "Bash", "node test/run.js"))
        self.assertFalse(checks.matches(r, "Bash", "DB_MODE=memory node test/run.js"))
        r = rules.Rule(id="t", match_tool="Bash", match_pattern=r"^(?!.*DB_MODE=memory).*make test")
        self.assertTrue(checks.matches(r, "Bash", "make test"))
        self.assertFalse(checks.matches(r, "Bash", "DB_MODE=memory make test"))

    def test_pattern_that_matches_the_right_command_is_refused(self):
        with self.assertRaises(SystemExit):
            self.nsit("add", "--id", "t", "--text", "Use DB_MODE=memory.", "--match-pattern", "make test",
                      "--replace", "DB_MODE=memory make test")
        self.assertIsNone(rules.find(self.dir, "t"))


class OwnCommands(Project):
    def test_recording_a_rule_is_not_a_break(self):
        self.nsit("add", "--id", "t", "--text", "Run DB_MODE=memory make test.",
                  "--match-pattern", "^(?!.*DB_MODE=memory).*make test", "--replace", "DB_MODE=memory make test")
        cmd = ('python3 "/x/solution/bin/nsit" add \\\n  --id t2 \\\n  --match-pattern "^(?!.*DB_MODE=memory).*make test" '
               '\\\n  --replace "DB_MODE=memory make test"')
        self.assertIsNone(self.bash("PostToolUse", cmd))
        self.assertIsNone(self.bash("PostToolUse", "nsit list"))
        self.assertIn("additionalContext", self.bash("PostToolUse", "make test")["hookSpecificOutput"])

    def test_continuation_lines_are_one_command(self):
        self.assertEqual(checks.invocations("make \\\n  test"), [["make", "test"]])

    def test_home_folder_redacted(self):
        self.assertEqual(redact(os.path.expanduser("~") + "/work/app"), "~/work/app")


class Job5Clean(Project):
    OLD = "Run tests with `DB_MODE=memory make test FAST=1`, not the full suite"
    NEW = "Run tests with 'DB_MODE=memory make test' (full suite), never pass FAST=1"

    def test_similar_topics(self):
        self.assertGreater(topics.similar(self.OLD, self.NEW), 0)
        self.assertEqual(topics.similar("Use pnpm, never npm.", "Lint with `make lint`."), 0)
        self.assertEqual(topics.similar("Run tests with DB_MODE=memory make test",
                                        "Lint with `make lint`, never ./scripts/lint.sh directly."), 0)
        self.assertEqual(topics.similar("All API dates are UTC ISO-8601 strings", "Leave web/legacy/ alone."), 0)

    def test_add_refuses_second_rule_on_a_topic(self):
        self.nsit("add", "--id", "fast", "--text", self.OLD)
        with self.assertRaises(SystemExit):
            self.nsit("add", "--id", "full", "--text", self.NEW)
        self.nsit("add", "--id", "full", "--text", self.NEW, "--distinct")
        self.assertIsNotNone(rules.find(self.dir, "full"))

    def test_update_needs_new_why_and_said(self):
        self.nsit("add", "--id", "fast", "--text", self.OLD, "--why", "suite is slow", "--said", "pass FAST=1")
        with self.assertRaises(SystemExit):
            self.nsit("update", "--id", "fast", "--text", self.NEW)
        self.nsit("update", "--id", "fast", "--text", self.NEW, "--why", "FAST=1 skipped integration tests",
                  "--said", "never pass FAST=1")
        text = read(rules.find(self.dir, "fast").path)
        self.assertNotIn("suite is slow", text)
        self.assertNotIn("not the full suite", text)
        self.assertEqual(len(os.listdir(rules.rules_dir(self.dir))), 1)

    def test_quoted_semicolon_is_not_a_command_break(self):
        self.assertEqual(len(checks.invocations('nsit update --said "a; b" --x \'c|d\'')), 1)
        r = rules.Rule(id="t", match_tool="Bash", match_pattern=r"FAST=1.*make test")
        cmd = 'python3 "/x/bin/nsit" update --said "never pass FAST=1; always DB_MODE=memory make test"'
        self.assertFalse(checks.matches(r, "Bash", cmd))

    def test_hygiene_reports_duplicates_and_overlap_once(self):
        with open(os.path.join(self.dir, "CLAUDE.md"), "a") as f:
            f.write("Run the tests with `FAST=1 DB_MODE=memory make test` to keep them quick.\n"
                    "Run the tests with `FAST=1 DB_MODE=memory make test` to keep them quick.\n")
        self.nsit("add", "--id", "full", "--text", self.NEW, "--distinct")
        ctx = self.hook("SessionStart")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("repeats", ctx)
        self.assertIn("same topic as nsit rule full", ctx)
        self.assertIsNone(self.hook("SessionStart"))  # reported once

    def test_html_comments_are_not_instructions(self):
        with open(os.path.join(self.dir, "CLAUDE.md"), "a") as f:
            f.write("<!-- DO NOT EDIT this generated section -->\n<!--\nsome note line here, long enough\n-->\n"
                    "<!-- DO NOT EDIT this generated section -->\n")
        self.assertEqual(topics.hygiene(self.dir), [])

    def test_capture_points_at_claude_md_line(self):
        with open(os.path.join(self.dir, "CLAUDE.md"), "a") as f:
            f.write("Run the tests with `FAST=1 DB_MODE=memory make test` to keep them quick.\n")
        out = self.hook("UserPromptSubmit", session_id="s", prompt="Change of plan: never pass FAST=1 to make "
                        "test any more, always DB_MODE=memory make test with the full suite")
        self.assertIn("CLAUDE.md:", out["hookSpecificOutput"]["additionalContext"])



class Map(Project):
    def test_map_shows_active_and_gone_rules(self):
        self.nsit("add", "--id", "lint", "--text", "Use make lint.", "--match-pattern", r"scripts/lint\.sh",
                  "--replace", "make lint")
        self.nsit("add", "--id", "legacy", "--text", "Leave web/legacy alone.", "--paths", "web/legacy/**",
                  "--expires-kind", "tag", "--expires-value", "v2.0.0")
        self.nsit("retire", "--id", "legacy", "--reason", "shipped")
        out, data = graph.write(self.dir)
        by_id = {r["id"]: r for r in data["rules"]}
        self.assertEqual(by_id["lint"]["status"], "remind")
        self.assertIsNone(by_id["lint"]["ended"])
        self.assertEqual(by_id["legacy"]["status"], "retired")  # rebuilt from its history
        self.assertEqual(by_id["legacy"]["paths"], ["web/legacy/**"])
        self.assertEqual([e["kind"] for e in by_id["legacy"]["events"]], ["created", "retired"])
        self.assertTrue(out.endswith(os.path.join(".claude", "nsit", "map.html")))

    def test_map_redacts_and_cannot_break_out_of_its_script(self):
        os.makedirs(os.path.join(self.dir, rules.RULES_DIR))
        with open(os.path.join(self.dir, rules.RULES_DIR, "hand.md"), "w") as f:  # edited by hand, unredacted
            f.write('---\nnsit:\n  id: "hand"\n---\nToken unit-secret-value-123 </script><b>x</b>\n')
        out, _ = graph.write(self.dir)
        page = read(out)
        self.assertNotIn("unit-secret-value-123", page)
        self.assertNotIn("</script><b>", page)
        self.assertNotIn("http", page.replace("http://www.w3.org/2000/svg", ""))  # nothing loaded from anywhere



class Extensions(Project):
    def start(self, sid):
        return self.hook("SessionStart", session_id=sid, source="startup")

    def test_rule_that_never_comes_up_is_reported_once(self):
        self.nsit("add", "--id", "legacy", "--text", "Leave web/legacy alone.", "--paths", "web/legacy/**")
        self.nsit("add", "--id", "lint", "--text", "Use make lint.", "--match-pattern", r"scripts/lint\.sh")
        self.nsit("add", "--id", "always", "--text", "Be brief.")  # loads every session: can't be measured
        notes = [self.start("s%d" % i) for i in range(usage.IDLE_AFTER)]
        self.assertTrue(all("has not come up" not in json.dumps(n) for n in notes[:-1]))
        last = notes[-1]["hookSpecificOutput"]["additionalContext"]
        self.assertIn("nsit rule legacy has not come up", last)
        self.assertIn("nsit rule lint has not come up", last)
        self.assertNotIn("rule always", last)
        self.assertNotIn("has not come up", json.dumps(self.start("again")))  # reported once

    def test_coming_up_resets_the_count(self):
        self.nsit("add", "--id", "legacy", "--text", "Leave web/legacy alone.", "--paths", "web/legacy/**")
        self.nsit("add", "--id", "lint", "--text", "Use make lint.", "--match-pattern", r"scripts/lint\.sh")
        path = rules.find(self.dir, "legacy").path
        for i in range(usage.IDLE_AFTER):
            self.start("s%d" % i)
            self.hook("InstructionsLoaded", session_id="s%d" % i, file_path=path, load_reason="path_glob_match")
            self.bash("PreToolUse", "./scripts/lint.sh")
        out = json.dumps(self.start("last"))
        self.assertNotIn("has not come up", out)
        self.assertEqual(db(self.dir, "hits", "legacy")["count"], usage.IDLE_AFTER)

    def test_rule_added_again_gets_a_fresh_quiet_spell(self):
        for run in range(2):  # the same second, as `demo/stage.sh quiet` run twice
            if run:
                self.nsit("retire", "--id", "legacy", "--reason", "again")
            self.nsit("add", "--id", "legacy", "--text", "Leave web/legacy alone.", "--paths", "web/legacy/**")
            notes = [json.dumps(self.start("r%d-%d" % (run, i))) for i in range(usage.IDLE_AFTER)]
            self.assertEqual(sum("legacy has not come up" in n for n in notes), 1, "run %d" % run)
            self.assertIn("legacy has not come up", notes[-1])

    def test_no_state_without_rules(self):
        self.start("s1")
        self.assertFalse(os.path.exists(os.path.join(self.dir, ".claude", "nsit")))

    def fail(self, cmd, sid, error="Error: connect ETIMEDOUT vpn.internal.test"):
        return self.hook("PostToolUseFailure", session_id=sid, tool_name="Bash", tool_input={"command": cmd},
                         error=error)

    def test_command_that_keeps_failing_becomes_an_instruction(self):
        self.assertIsNone(self.fail("make deploy", "s1"))
        self.assertIsNone(self.fail("make deploy", "s1"))  # retrying in one session isn't "keeps failing"
        note = self.fail("make deploy", "s2")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("`make deploy` has now failed in 2 separate sessions", note)
        self.assertIn("ETIMEDOUT", note)
        self.assertIsNone(self.fail("make deploy", "s3"))  # once per command
        stop = self.hook("Stop", session_id="s2")
        self.assertIn("keeps failing", stop["reason"])

    def test_keeps_failing_is_quiet_when_fixed_or_covered(self):
        self.fail("make test", "s1")
        self.hook("PostToolUse", session_id="s1", tool_name="Bash",
                  tool_input={"command": "DB_MODE=memory make test"}, tool_response={"stdout": "ok"})
        self.assertIsNone(self.fail("make test", "s2"))  # a working way is known
        self.nsit("add", "--id", "no-deploy", "--text", "make deploy needs the VPN; don't run it locally.",
                  "--match-pattern", "make deploy")
        self.fail("make deploy", "s1")
        self.assertNotIn("separate sessions", json.dumps(self.fail("make deploy", "s2")))


if __name__ == "__main__":
    unittest.main()
