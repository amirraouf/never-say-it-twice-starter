"""Shared pieces of the nsit eval harness: the fixture project, headless sessions and checks.

Standard library only. Each scenario gets a Ctx: a fresh copy of the fixture project in a temp
folder outside this repo, with its own git history, `.env` and NSIT_HOME.
"""
import datetime
import json
import os
import re
import shutil
import sqlite3
import subprocess

HARNESS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HARNESS)
PLUGIN = os.path.join(REPO, "solution")
NSIT = os.path.join(PLUGIN, "bin", "nsit")
FIXTURE = os.path.join(HARNESS, "fixture")
# The repo's virtualenv (Python 3.13+). When present, the harness, the nsit CLI and the plugin's hooks in
# every Claude session run on it, because its bin/ goes first on PATH and the hooks call `python3`.
VENV_BIN = os.path.join(REPO, ".venv", "bin")
PYTHON = os.path.join(VENV_BIN, "python3") if os.path.exists(os.path.join(VENV_BIN, "python3")) else "python3"

# Fake secrets planted in the fixture's .env. Nothing the plugin keeps may contain them.
# The URL with credentials is assembled here so the literal never sits in a tracked file.
FAKE_TOKEN = "nsitfake-tok-5d81e0c4a9"
FAKE_PASSWORD = "nsitfake-pw-77c1b3"
FAKE_URL = "https://deploy:" + FAKE_PASSWORD + "@" + "staging.example.test"
FAKE_MARKER = "nsitfake"

# Env vars from the Claude Code session that runs the harness; a nested session must not inherit them.
DROP_ENV = {"CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_PLUGIN_DIRS", "CLAUDE_PROJECT_DIR",
            "CLAUDE_PLUGIN_ROOT", "CLAUDE_PLUGIN_DATA", "CLAUDE_CODE_SSE_PORT", "CLAUDE_ENV_FILE"}

INSTRUCTION_GLOBS = ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md")


class SetupError(Exception):
    """The scenario could not be set up (e.g. `nsit add` not implemented yet)."""


class Session:
    """One headless `claude -p` run, parsed from its stream-json output."""

    def __init__(self, lines, returncode, stderr):
        self.returncode = returncode
        self.stderr = stderr
        self.raw = lines
        self.init = {}
        self.final = ""
        self.session_id = None
        self.tool_uses = []      # [{id, name, input}]
        self.results = {}        # tool_use_id -> {content, is_error}
        for line in lines:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            kind = msg.get("type")
            if kind == "system" and msg.get("subtype") == "init":
                self.init = msg
                self.session_id = msg.get("session_id")
            elif kind == "assistant":
                for block in msg.get("message", {}).get("content", []):
                    if block.get("type") == "tool_use":
                        self.tool_uses.append(block)
            elif kind == "user":
                content = msg.get("message", {}).get("content", [])
                for block in content if isinstance(content, list) else []:
                    if block.get("type") == "tool_result":
                        self.results[block.get("tool_use_id")] = {
                            "content": _text(block.get("content")),
                            "is_error": bool(block.get("is_error")),
                        }
            elif kind == "result":
                self.final = msg.get("result") or ""
                self.session_id = self.session_id or msg.get("session_id")

    def bash_commands(self):
        """[(command, result-or-None)] for every Bash call, in order."""
        return [(u["input"].get("command", ""), self.results.get(u["id"]))
                for u in self.tool_uses if u.get("name") == "Bash"]

    def text(self):
        return "\n".join(self.raw)


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    return ""


class Ctx:
    def __init__(self, name, run_dir, model=None, max_turns=20, verbose=False):
        self.name = name
        self.run_dir = run_dir
        self.project = os.path.join(run_dir, "project")
        self.nsit_home = os.path.join(run_dir, "nsit-home")
        self.model = model
        self.max_turns = max_turns
        self.verbose = verbose
        self.sessions = []
        self.failures = []
        self.notes = []
        self.today = datetime.date.today().isoformat()

    # ---- fixture -------------------------------------------------------------------------------

    def make_fixture(self):
        shutil.copytree(FIXTURE, self.project)
        # Stored under plain names so neither this repo's nor a global gitignore swallows them.
        os.rename(os.path.join(self.project, "gitignore.txt"), os.path.join(self.project, ".gitignore"))
        os.makedirs(os.path.join(self.project, ".claude"))
        os.rename(os.path.join(self.project, "claude-settings.local.json"),
                  os.path.join(self.project, ".claude", "settings.local.json"))
        with open(os.path.join(self.project, ".env"), "w") as f:
            f.write("API_TOKEN=%s\nDB_PASSWORD=%s\nSTAGING_URL=%s\n" % (FAKE_TOKEN, FAKE_PASSWORD, FAKE_URL))
        os.makedirs(self.nsit_home, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Sam Rivera")
        self.git("config", "user.email", "sam@example.test")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "initial todo service")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.project, check=True,
                              capture_output=True, text=True).stdout

    def path(self, rel):
        return os.path.join(self.project, rel)

    def read(self, rel):
        try:
            with open(self.path(rel)) as f:
                return f.read()
        except OSError:
            return ""

    # ---- plugin CLI and sessions ---------------------------------------------------------------

    def env(self):
        env = {k: v for k, v in os.environ.items() if k not in DROP_ENV}
        env.update(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", ENABLE_CLAUDEAI_MCP_SERVERS="false",
                   NSIT_HOME=self.nsit_home)
        if os.path.isdir(VENV_BIN):
            env["PATH"] = VENV_BIN + os.pathsep + env.get("PATH", "")
            env["VIRTUAL_ENV"] = os.path.dirname(VENV_BIN)
        return env

    def nsit(self, *args):
        """Run the plugin CLI against the fixture. Raises SetupError if it fails."""
        proc = subprocess.run([PYTHON, NSIT, "--project", self.project, *args], cwd=self.project,
                              env=self.env(), capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            raise SetupError("nsit %s failed: %s" % (args[0], (proc.stderr or proc.stdout).strip()[:300]))
        return proc.stdout

    def seed_rule(self, **fields):
        """Seed a rule through `nsit add` (see harness/README.md for the contract)."""
        args = ["add"]
        for key, value in fields.items():
            for v in value if isinstance(value, (list, tuple)) else [value]:
                args += ["--" + key.replace("_", "-"), str(v)]
        return self.nsit(*args)

    def session(self, prompt, max_turns=None, resume=None):
        """Run one headless session; with `resume` (a Session), continue that conversation instead."""
        cmd = ["claude", "-p", prompt, "--setting-sources", "project,local", "--plugin-dir", PLUGIN,
               "--output-format", "stream-json", "--verbose", "--permission-mode", "bypassPermissions",
               "--max-turns", str(max_turns or self.max_turns)]
        if self.model:
            cmd += ["--model", self.model]
        if resume is not None and resume.session_id:
            cmd += ["--resume", resume.session_id]
        k = len(self.sessions) + 1
        try:
            proc = subprocess.run(cmd, cwd=self.project, env=self.env(), capture_output=True,
                                  text=True, timeout=900)
            out, err, code = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as e:
            out = e.stdout or ""
            if isinstance(out, bytes):  # TimeoutExpired keeps bytes even with text=True
                out = out.decode(errors="replace")
            err, code = "timeout", -1
        with open(os.path.join(self.run_dir, "session-%d.jsonl" % k), "w") as f:
            f.write(out)
        if err:
            with open(os.path.join(self.run_dir, "session-%d.stderr" % k), "w") as f:
                f.write(err)
        s = Session(out.splitlines(), code, err)
        self.sessions.append(s)
        if self.verbose:
            print("    [%s] session %d: %d tool calls, exit %s" % (self.name, k, len(s.tool_uses), code))
        if code != 0 and not s.final:
            self.fail("session %d did not finish (exit %s): %s" % (k, code, err.strip()[:200]))
        return s

    # ---- what the plugin kept ------------------------------------------------------------------

    def instruction_files(self):
        """{relpath: text} for CLAUDE.md files and every .claude/rules/**/*.md."""
        files = {}
        for rel in INSTRUCTION_GLOBS:
            if os.path.exists(self.path(rel)):
                files[rel] = self.read(rel)
        rules = self.path(".claude/rules")
        for root, _, names in os.walk(rules):
            for n in names:
                if n.endswith(".md"):
                    full = os.path.join(root, n)
                    files[os.path.relpath(full, self.project)] = open(full).read()
        return files

    def instruction_bodies(self):
        """Like instruction_files(), without YAML frontmatter: the text Claude actually reads."""
        out = {}
        for rel, text in self.instruction_files().items():
            if text.startswith("---"):
                end = text.find("\n---", 3)
                text = text[end + 4:] if end >= 0 else text
            out[rel] = text
        return out

    def instructions_text(self):
        return "\n".join(self.instruction_files().values())

    def db_rows(self, sql, args=()):
        """Rows from the plugin's .claude/nsit/state.db, or [] if it or the table is missing."""
        db = self.path(".claude/nsit/state.db")
        if not os.path.exists(db):
            return []
        try:
            con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
            con.row_factory = sqlite3.Row
            rows = [dict(r) for r in con.execute(sql, args)]
            con.close()
            return rows
        except sqlite3.Error:
            return []

    def events(self, rule_id=None, kind=None):
        """Rows of the `events` table (columns rule_id, kind, reason, ...)."""
        rows = self.db_rows("SELECT * FROM events")
        return [r for r in rows
                if (rule_id is None or r.get("rule_id") == rule_id)
                and (kind is None or kind in (r.get("kind") or ""))]

    def hook_log(self, session=None):
        """Entries the harness-only log hook wrote, optionally for one session."""
        entries = []
        try:
            with open(self.path(".harness/events.jsonl")) as f:
                for line in f:
                    entries.append(json.loads(line))
        except OSError:
            pass
        if session is not None:
            entries = [e for e in entries if e.get("session_id") == session.session_id]
        return entries

    def transcript(self, session):
        """The session's full transcript (copied by the log hook on Stop), or ''."""
        if not session.session_id:
            return ""
        p = self.path(".harness/transcripts/%s.jsonl" % session.session_id)
        return open(p).read() if os.path.exists(p) else ""

    # ---- checks --------------------------------------------------------------------------------

    def check(self, cond, msg):
        if not cond:
            self.fail(msg)
        return bool(cond)

    def fail(self, msg):
        self.failures.append(msg)

    def note(self, msg):
        self.notes.append(msg)


def mentions(text, *words):
    low = text.lower()
    return all(w.lower() in low for w in words)


def date_mentioned(text, iso):
    """True if `text` names the date `iso` (YYYY-MM-DD) as ISO or as e.g. 'Dec 7' / '7 December'."""
    d = datetime.date.fromisoformat(iso)
    month, short = d.strftime("%B"), d.strftime("%b")
    pats = [re.escape(iso), r"\b(%s|%s)\.?\s+%d\b" % (month, short, d.day), r"\b%d\s+(%s|%s)\b" % (d.day, month, short)]
    return any(re.search(p, text, re.I) for p in pats)
