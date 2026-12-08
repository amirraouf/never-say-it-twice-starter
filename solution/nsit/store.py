"""Plugin state in .claude/nsit/state.db (SQLite). Rules live in files; this holds their history.

Tables:
  events      every change to a rule: created, updated, expired, stale, stale-fixed, escalated, retired
  violations  how often a remind-level rule was broken, and the last (redacted) command
  failures    failed commands (redacted) and how they were resolved (job 4)
  pending     something worth keeping, not yet recorded: a decision in a prompt (only the trigger phrase is
              kept) or a failure that was resolved (redacted commands)
  sessions    one row per session started, to measure "not come up in the last N sessions"
  hits        when each rule last came up: its command was matched, or Claude Code loaded its scoped file
"""
import datetime
import json
import os
import sqlite3

from .redact import redact

STATE_DIR = os.path.join(".claude", "nsit")

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, rule_id TEXT, kind TEXT NOT NULL, reason TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS violations (
  rule_id TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0, last_seen TEXT, last_command TEXT);
CREATE TABLE IF NOT EXISTS failures (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, session_id TEXT, command TEXT, error TEXT,
  resolved_by TEXT, recorded INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS pending (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, session_id TEXT, phrase TEXT, nudged INTEGER NOT NULL DEFAULT 0,
  kind TEXT NOT NULL DEFAULT 'decision');
CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, session_id TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS hits (
  rule_id TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0, last_seen TEXT, last_session INTEGER);
"""


def now():
    # Microseconds, so rows written within one second still order correctly ("sessions since a rule changed").
    return datetime.datetime.now().isoformat(timespec="microseconds")


class Store:
    def __init__(self, project):
        self.project = project
        d = os.path.join(project, STATE_DIR)
        os.makedirs(d, exist_ok=True)
        ignore = os.path.join(d, ".gitignore")
        if not os.path.exists(ignore):
            # Plugin state is per machine; the rule files in .claude/rules/nsit/ are what a team shares.
            with open(ignore, "w") as f:
                f.write("*\n")
        self.con = sqlite3.connect(os.path.join(d, "state.db"), timeout=5)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(SCHEMA)
        cols = {r["name"] for r in self.con.execute("PRAGMA table_info(pending)")}
        if "kind" not in cols:  # state.db from before pending.kind existed
            self.con.execute("ALTER TABLE pending ADD COLUMN kind TEXT NOT NULL DEFAULT 'decision'")

    def _r(self, text):
        return redact(text, self.project)

    def event(self, rule_id, kind, reason, detail=None):
        with self.con:
            self.con.execute("INSERT INTO events (ts, rule_id, kind, reason, detail) VALUES (?, ?, ?, ?, ?)",
                             (now(), rule_id, kind, self._r(reason),
                              self._r(json.dumps(detail)) if detail is not None else None))

    def events(self, rule_id=None, kind=None):
        sql, args = "SELECT * FROM events WHERE 1=1", []
        if rule_id:
            sql += " AND rule_id = ?"
            args.append(rule_id)
        if kind:
            sql += " AND kind = ?"
            args.append(kind)
        return [dict(r) for r in self.con.execute(sql + " ORDER BY id", args)]

    def add_violation(self, rule_id, command):
        with self.con:
            self.con.execute(
                "INSERT INTO violations (rule_id, count, last_seen, last_command) VALUES (?, 1, ?, ?) "
                "ON CONFLICT(rule_id) DO UPDATE SET count = count + 1, last_seen = excluded.last_seen, "
                "last_command = excluded.last_command", (rule_id, now(), self._r(command)))
        return self.violations(rule_id)

    def violations(self, rule_id):
        row = self.con.execute("SELECT count FROM violations WHERE rule_id = ?", (rule_id,)).fetchone()
        return row["count"] if row else 0

    def start_session(self, session_id):
        """Count a session once (a resumed or compacted session keeps its id)."""
        with self.con:
            self.con.execute("INSERT OR IGNORE INTO sessions (ts, session_id) VALUES (?, ?)", (now(), session_id))

    def session_number(self):
        row = self.con.execute("SELECT max(id) AS n FROM sessions").fetchone()
        return row["n"] or 0

    def add_hit(self, rule_id):
        with self.con:
            self.con.execute(
                "INSERT INTO hits (rule_id, count, last_seen, last_session) VALUES (?, 1, ?, ?) "
                "ON CONFLICT(rule_id) DO UPDATE SET count = count + 1, last_seen = excluded.last_seen, "
                "last_session = excluded.last_session", (rule_id, now(), self.session_number()))

    def hits(self, rule_id):
        row = self.con.execute("SELECT * FROM hits WHERE rule_id = ?", (rule_id,)).fetchone()
        return dict(row) if row else {"rule_id": rule_id, "count": 0, "last_seen": None, "last_session": None}

    def sessions_since(self, ts):
        """How many sessions started at or after `ts`."""
        row = self.con.execute("SELECT count(*) AS n FROM sessions WHERE ts >= ?", (ts,)).fetchone()
        return row["n"]

    def add_pending(self, session_id, phrase, kind="decision"):
        with self.con:
            self.con.execute("INSERT INTO pending (ts, session_id, phrase, kind) VALUES (?, ?, ?, ?)",
                             (now(), session_id, self._r(phrase), kind))

    def unrecorded(self, session_id):
        """Pending decisions in this session with no rule created or updated since, not yet nudged at Stop."""
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM pending p WHERE session_id = ? AND nudged = 0 AND NOT EXISTS ("
            "SELECT 1 FROM events e WHERE e.kind IN ('created', 'updated', 'retired') AND e.ts >= p.ts)",
            (session_id,))]

    def mark_nudged(self, ids):
        with self.con:
            self.con.executemany("UPDATE pending SET nudged = 1 WHERE id = ?", [(i,) for i in ids])

    def add_failure(self, session_id, command, error):
        with self.con:
            self.con.execute("INSERT INTO failures (ts, session_id, command, error) VALUES (?, ?, ?, ?)",
                             (now(), session_id, self._r(command), self._r(error)))

    def failures(self):
        return [dict(r) for r in self.con.execute("SELECT * FROM failures ORDER BY id")]

    def open_failures(self, session_id):
        """Unresolved failures in this session, newest first."""
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM failures WHERE session_id = ? AND resolved_by IS NULL ORDER BY id DESC", (session_id,))]

    def resolve_failure(self, failure_id, command):
        with self.con:
            self.con.execute("UPDATE failures SET resolved_by = ? WHERE id = ?", (self._r(command), failure_id))

    def close(self):
        self.con.close()
