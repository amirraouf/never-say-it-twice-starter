"""Learn from what went wrong (job 4): a failed command, then a working one for the same task.

Deterministic: the plugin only notices that a failure was followed by a working variant and tells Claude,
who words the rule with /nsit:learn. Only a redacted command and a one-line error summary are stored,
never the raw output.
"""
import json
import os
import re

from . import rules
from .checks import ASSIGN, VIEWERS, invocations, matches, program, runs_nsit

ERROR_LINE = re.compile(r"\b(error|errors|fail|failed|failure|not found|no such|denied|refused|missing|cannot|can't|"
                        r"invalid|unknown)\b", re.I)
ERRNO = re.compile(r"\bE[A-Z]{3,}\b")  # ENOENT, ECONNREFUSED; case matters, or "Exit" would match
EXIT_LINE = re.compile(r"^Exit code \d+$")  # Claude Code's own header on a failed Bash result
LOCATION = re.compile(r"^\S+:\d+(:\d+)?$")  # a bare "file:line", as stack traces print
MAX = 200
REPEAT_SESSIONS = 2  # failing the same way in this many sessions, never fixed, makes it worth an instruction

# A failure hidden by a pipe: `make test 2>&1 | tail -40` exits 0 because tail does. Only signs that are clearly
# a failure count here, so "3 passed, 0 failed" or an error message that is someone's data does not.
HIDDEN_FAILURE = re.compile(r"\bE(?:CONNREFUSED|NOENT|ACCES|ADDRINUSE|TIMEDOUT|NOTFOUND)\b|^\w*Error: |^npm ERR!|"
                            r"^make: \*\*\*|^Traceback \(most recent call last\)|command not found|"
                            r"\b[1-9]\d* (?:tests? )?(?:failed|failing)\b", re.M)
REDIRECT = re.compile(r"^\d*[<>]")


def summary(error, project=None):
    """One short line that says what went wrong: the first line naming an error, else the last line.

    Paths inside the project become relative and other absolute paths are cut to their last part, so the
    summary holds no personal folder names.
    """
    lines = [l.strip() for l in (error or "").splitlines() if l.strip()]
    lines = [l for l in lines if not LOCATION.match(l) and not EXIT_LINE.match(l)
             and not l.lower().startswith(("at ", "node:", "traceback", "^", "throw "))] or lines
    if not lines:
        return ""
    pick = next((l for l in lines if ERROR_LINE.search(l) or ERRNO.search(l)), lines[-1])
    if project:
        pick = pick.replace(os.path.realpath(project) + "/", "").replace(project + "/", "")
    pick = re.sub(r"(?<![\w.])/(?:[^/\s]+/)+([^/\s]+)", r"\1", pick)
    return pick[:MAX]


def words(command):
    """The words of a command line without VAR=value assignments, flags or quotes."""
    out = []
    for inv in invocations(command):
        out += [w for w in inv if not w.startswith("-") and not ASSIGN.match(w)]
    return out


def same_task(failed, worked):
    """True if `worked` looks like another way to do what `failed` tried."""
    if failed.strip() == worked.strip():
        return False  # the same command passing on retry teaches nothing
    a, b = words(failed), words(worked)
    if not a or not b:
        return False
    if " ".join(a) in " ".join(b) or " ".join(b) in " ".join(a):
        return True  # e.g. `make test` -> `DB_MODE=memory make test`
    sa, sb = set(a), set(b)
    return a[0] == b[0] and len(sa & sb) / len(sa | sb) >= 0.5


def hidden_failure(command, output):
    """If a piped command printed a clear failure, return the part that failed (e.g. `make test`), else None.

    The command's own exit code is lost in the pipe, so the output decides. Commands that only look at things
    (`grep error src | head`) are skipped: their output is someone else's text. With more than one command that
    could have failed, nothing is blamed.
    """
    if "|" not in command or not HIDDEN_FAILURE.search(output or ""):
        return None
    # The `1` left over when `2>&1` is split on `&` is not a command.
    doers = [inv for inv in invocations(command) if program(inv) not in VIEWERS and not program(inv).isdigit()]
    if len(doers) != 1:
        return None  # nothing but viewers, or more than one command that could have failed
    return " ".join(w for w in doers[0] if not REDIRECT.match(w)) or None


def output_text(response):
    """What a Bash call printed, from PostToolUse's tool_response."""
    if isinstance(response, dict):
        return "\n".join(str(response.get(k) or "") for k in ("stdout", "stderr"))
    return str(response or "")


def is_own(command):
    return runs_nsit(command)


def on_failure(store, session_id, command, error):
    """Record the failure. If the command keeps failing across sessions and nothing fixed it, return a note."""
    if is_own(command):
        return None
    store.add_failure(session_id, command, summary(error, store.project))
    return keeps_failing(store, session_id, command)


def keeps_failing(store, session_id, command):
    """A command that failed the same way in REPEAT_SESSIONS sessions and was never fixed is something about
    the project worth an instruction, even with no working way found yet. Reported once per command."""
    key = " ".join(words(command))
    same = [f for f in store.failures() if " ".join(words(f["command"])) == key]
    if any(f["resolved_by"] for f in same) or len({f["session_id"] for f in same}) < REPEAT_SESSIONS:
        return None
    if any(e["detail"] == store._r(json.dumps(key)) for e in store.events(kind="keeps-failing")):
        return None
    if any(matches(r, "Bash", command) or key in r.text for r in rules.load_all(store.project)):
        return None  # a rule already covers it
    error = same[-1]["error"] or "no error text"
    sessions = len({f["session_id"] for f in same})
    store.event(None, "keeps-failing", "`%s` failed in %d sessions: %s" % (command, sessions, error), key)
    store.add_pending(session_id, "`%s` keeps failing (%s)" % (command, error), kind="repeat")
    return ("`%s` has now failed in %d separate sessions, the same way each time (%s), and no session found a "
            "way that works. That is something about this project the next session should know before trying "
            "it again, so the nsit:learn skill keeps it as an observation, not a decision: what is known "
            "(the command fails here and how), with --who \"observed by Claude\", the error as --why and "
            "--said, and no quote from the person needed. Leave --match-pattern out: the rule informs rather "
            "than counts breaks, and it is retired with /nsit:forget once the cause is fixed. If the person "
            "knows the cause or the right way, their words go in instead." % (command, sessions, error))



def on_success(store, session_id, command):
    """If this command resolves an earlier failure in the session, return a note for Claude."""
    if is_own(command):
        return None
    for f in store.open_failures(session_id):
        if same_task(f["command"], command):
            store.resolve_failure(f["id"], command)
            store.add_pending(session_id, "`%s` failed; `%s` worked" % (f["command"], command), kind="failure")
            return ("Learned the hard way this session: `%s` failed (%s), and `%s` worked. That is how this "
                    "project really works, and the next session will hit the same failure unless it is kept: "
                    "the nsit:learn skill records it as a project-wide rule (the working command in --text, the "
                    "failure in --why), or updates the rule on that topic if one exists."
                    % (f["command"], f["error"] or "no error text", command))
    return None
