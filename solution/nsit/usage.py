"""Retire rules that never matter (an extension from the brief).

A rule "comes up" when its command is matched (PreToolUse) or when Claude Code loads its scoped file because
Claude touched a matching path (InstructionsLoaded). A rule that has not come up for IDLE_AFTER sessions is
reported once, and the person decides whether to retire it: nothing is retired here.

Rules that load in every session and have no command pattern can't be measured this way, so they are never
reported.
"""
import os

from . import rules

IDLE_AFTER = 10  # sessions without the rule coming up


def measurable(rule):
    return bool(rule.paths or rule.match_pattern)


def _since(store, rule):
    """When the rule last came up, or was created or changed: the start of its quiet spell."""
    marks = [e["ts"] for e in store.events(rule.id) if e["kind"] in ("created", "updated", "stale-fixed")]
    last_hit = store.hits(rule.id)["last_seen"]
    if last_hit:
        marks.append(last_hit)
    return max(marks) if marks else None


def idle(store, all_rules):
    """[(rule, sessions, since)] for measurable rules quiet for IDLE_AFTER sessions and not yet reported."""
    out = []
    for r in all_rules:
        if not measurable(r):
            continue
        since = _since(store, r)
        if not since:
            continue
        n = store.sessions_since(since)
        if n >= IDLE_AFTER and not _reported(store, r):
            out.append((r, n, since))
    return out


def _reported(store, rule):
    """Already reported for this quiet spell: an idle event after the rule's last change and last hit.
    Changes are ordered by event id, which, unlike a timestamp, can't tie within one second."""
    evs = store.events(rule.id)
    changed = max([e["id"] for e in evs if e["kind"] in ("created", "updated", "stale-fixed")] or [0])
    last_hit = store.hits(rule.id)["last_seen"]
    return any(e["kind"] == "idle" and e["id"] > changed and (not last_hit or e["ts"] >= last_hit) for e in evs)


def report(store, all_rules):
    notes = []
    for r, n, since in idle(store, all_rules):
        where = ("nothing under %s was touched" % ", ".join(r.paths) if r.paths
                 else "its command was not run")
        store.event(r.id, "idle", "not come up in %d sessions (%s since %s)" % (n, where, since[:10]))
        notes.append("nsit rule %s has not come up in the last %d sessions: %s since %s. It may no longer "
                     "matter. Retiring it is the person's call: mention it once, and suggest `/nsit:forget %s` "
                     "if it is obsolete." % (r.id, n, where, since[:10], r.id))
    return notes


def rule_for_file(project, path):
    """The nsit rule stored in `path`, if that file is one."""
    d = os.path.realpath(rules.rules_dir(project))
    if not path or not os.path.realpath(path).startswith(d + os.sep):
        return None
    try:
        with open(path) as f:
            return rules.parse(f.read(), path)
    except OSError:
        return None
