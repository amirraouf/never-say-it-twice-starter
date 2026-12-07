"""Deterministic checks: does a command break a rule, has a rule expired, has it gone stale.

No model is involved here: whether a rule applies is always decided by this code.
"""
import datetime
import json
import os
import re
import shlex
import subprocess

# Commands that only look at things. A rule about running `scripts/lint.sh` must not block `cat scripts/lint.sh`.
VIEWERS = {"cat", "less", "more", "head", "tail", "grep", "rg", "ag", "ls", "wc", "file", "stat", "echo",
           "printf", "find", "diff", "git", "nsit", "sed", "awk", "type", "which"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=\S*$")


def split_commands(command):
    """Split a shell line on ; & | and newlines that are outside quotes."""
    parts, cur, quote, i = [], [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            cur.append(c)
            if c == "\\" and quote == '"' and i + 1 < len(command):
                cur.append(command[i + 1])
                i += 1
            elif c == quote:
                quote = None
        elif c in "'\"":
            quote = c
            cur.append(c)
        elif c in ";&|\n":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    parts.append("".join(cur))
    return parts


def invocations(command):
    """The simple commands in a shell line, as word lists (leading VAR=value assignments kept)."""
    out = []
    command = (command or "").replace("\\\n", " ")  # a backslash-newline continues the same command
    for part in split_commands(command):
        part = part.strip().lstrip("({").strip()
        if not part:
            continue
        try:
            words = shlex.split(part)
        except ValueError:
            words = part.split()
        if words:
            out.append(words)
    return out


def program(words):
    """The command being run: the first word that is not a VAR=value assignment, or ''."""
    for w in words:
        if not ASSIGN.match(w):
            return os.path.basename(w)
    return ""


def runs_nsit(command):
    """True if the command line runs the nsit CLI itself."""
    return any(program(w) == "nsit" or any(x.endswith("/bin/nsit") for x in w) for w in invocations(command))


def matches(rule, tool_name, command):
    """True if running `command` with `tool_name` breaks `rule`."""
    if not rule.match_pattern or (rule.match_tool or "Bash") != tool_name:
        return False
    try:
        pat = re.compile(rule.match_pattern)
    except re.error:
        return False
    if runs_nsit(command):
        return False  # recording or listing a rule never breaks it
    for words in invocations(command):
        if program(words) in VIEWERS:
            continue
        # Assignments stay in, so a rule can tell `make test` from `DB_MODE=memory make test`.
        if pat.search(" ".join(words)):
            return True
    return False


# ---- expiry ---------------------------------------------------------------------------------------

def git(project, *args):
    try:
        p = subprocess.run(["git", "-C", project, *args], capture_output=True, text=True, timeout=5)
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def expired(project, rule, today=None):
    """Return the reason the rule's end condition is met, or None if it still applies."""
    kind, value = rule.expires_kind, rule.expires_value
    if not kind or not value:
        return None
    if kind == "tag":
        code, _ = git(project, "rev-parse", "-q", "--verify", "refs/tags/" + value)
        return "tag %s now exists" % value if code == 0 else None
    if kind == "date":
        today = today or datetime.date.today().isoformat()
        return "date %s has passed (today is %s)" % (value, today) if today >= value else None
    if kind == "file_absent":
        return "%s no longer exists" % value if not os.path.exists(os.path.join(project, value)) else None
    if kind == "file_exists":
        return "%s now exists" % value if os.path.exists(os.path.join(project, value)) else None
    if kind == "merged_branch":
        code, _ = git(project, "rev-parse", "-q", "--verify", value)
        if code != 0:
            return None  # branch unknown here: we can't tell, so the rule stays
        code, _ = git(project, "merge-base", "--is-ancestor", value, "HEAD")
        return "branch %s is merged into HEAD" % value if code == 0 else None
    return None


# ---- stale references ----------------------------------------------------------------------------

PATH_RE = re.compile(r"(?<![\w/.:-])(\.{0,2}/?[\w.-]+(?:/[\w.-]+)+|[\w-]+(?:\.[\w-]+)*\.(?:sh|py|js|ts|mjs|cjs|rb|go|rs|json|ya?ml|toml|cfg|ini|lock))(?![\w/*-])")
MAKE_RE = re.compile(r"\bmake\s+([A-Za-z0-9_][\w.-]*)")
NPM_RE = re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+run\s+([\w:.-]+)")


def path_refs(text):
    refs = []
    for m in PATH_RE.finditer(text or ""):
        ref = m.group(1).rstrip(".")
        if "://" in ref or ref.startswith(("http", "www.")) or re.match(r"^v?\d+(\.\d+)+$", ref):
            continue
        refs.append(ref)
    return refs


def _norm(ref):
    return ref[2:] if ref.startswith("./") else ref


def renamed_to(project, ref):
    """If git history shows `ref` was renamed, the newest name; else None."""
    # No pathspec: limited to the old path, git sees a deletion, not a rename. The last 500 commits is plenty.
    code, out = git(project, "log", "-M", "--diff-filter=R", "--name-status", "--format=", "-n", "500")
    if code != 0:
        return None
    path = _norm(ref)
    target = None
    for line in reversed(out.splitlines()):  # oldest first, follow a chain of renames
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].startswith("R") and parts[1] == path:
            path = target = parts[2]
    return target


def ever_tracked(project, ref):
    code, out = git(project, "log", "--all", "--format=%h", "-1", "--", _norm(ref))
    return code == 0 and bool(out)


def make_targets(project):
    try:
        with open(os.path.join(project, "Makefile")) as f:
            return set(re.findall(r"^([A-Za-z0-9_][\w.-]*)\s*:(?!=)", f.read(), re.M))
    except OSError:
        return None


def npm_scripts(project):
    try:
        with open(os.path.join(project, "package.json")) as f:
            return set((json.load(f).get("scripts") or {}).keys())
    except (OSError, ValueError):
        return None


def stale_refs(project, rule):
    """[(ref, problem, replacement-or-None)] for things the rule names that are gone."""
    text = " ".join(x for x in (rule.text, rule.replace) if x)
    found = []
    for ref in path_refs(text):
        if os.path.exists(os.path.join(project, _norm(ref))):
            continue
        # Only paths that once existed: a rule may name a file that is yet to be created.
        if not ever_tracked(project, ref):
            continue
        new = renamed_to(project, ref)
        if new and ref.startswith("./"):
            new = "./" + new
        found.append((ref, "%s no longer exists" % ref + (" (renamed to %s)" % new if new else ""), new))
    targets = make_targets(project)
    if targets is not None:
        for t in MAKE_RE.findall(text):
            if t not in targets:
                found.append(("make " + t, "Makefile has no target %s" % t, None))
    scripts = npm_scripts(project)
    if scripts is not None:
        for s in NPM_RE.findall(text):
            if s not in scripts:
                found.append(("run " + s, "package.json has no script %s" % s, None))
    return found
