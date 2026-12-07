"""Claude Code hook handlers. Each reads the hook input dict and returns the JSON to print (or None).

Output formats are in notes/hooks-api.md. A hook must never break the session, so callers catch errors.
"""
import os

from . import capture, checks, maintain, rules
from .store import Store

ESCALATE_AT = 2  # a remind rule broken this many times becomes a block rule


def project_dir(data):
    return os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()


def context(event, text):
    if not text:
        return None
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text[:9500]}}


HOW_ENFORCEMENT_WORKS = (
    "nsit rules in .claude/rules/nsit/ record what this team agreed, with who, when and why. A remind-level "
    "rule is the default way of working: when the person explicitly asks to deviate from it, that is their "
    "call to make, and the plugin counts each deviation. A rule broken %d times is switched to block level, "
    "and from then on the plugin's hook denies the matching command when it runs, with the reason and the "
    "command to use instead."
    % ESCALATE_AT)


def session_start(data):
    project = project_dir(data)
    notes = maintain.run(project)
    if any(r.match_pattern for r in rules.load_all(project)):
        notes.append(HOW_ENFORCEMENT_WORKS)
    return context("SessionStart", "\n".join(notes))


def user_prompt_submit(data):
    project = project_dir(data)
    # Conditions can be met mid-session (a tag pushed, a date passed), so expiry runs on every prompt.
    notes = maintain.run(project, repeat_flags=False)
    phrase = capture.detect(data.get("prompt", ""))
    if phrase:
        store = Store(project)
        try:
            store.add_pending(data.get("session_id"), phrase)
        finally:
            store.close()
        notes.append(capture.nudge(project, phrase, rules.load_all(project)))
    return context("UserPromptSubmit", "\n".join(notes))


def pre_tool_use(data):
    project = project_dir(data)
    tool, command = data.get("tool_name"), (data.get("tool_input") or {}).get("command", "")
    hit = [r for r in rules.load_all(project) if checks.matches(r, tool, command)]
    if not hit:
        return None
    blocking = [r for r in hit if r.enforce == "block"]
    store = Store(project)
    try:
        if blocking:
            r = blocking[0]
            store.event(r.id, "blocked", "denied: %s" % command)
            reason = ('Blocked by project rule %s: %s Run `%s` instead.'
                      % (r.id, r.body(), r.replace) if r.replace else
                      "Blocked by project rule %s: %s" % (r.id, r.body()))
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": reason}}
        notes = []
        for r in hit:
            n = store.violations(r.id)
            notes.append("Project rule %s applies to this command: %s%s It has been broken %d time(s); at %d "
                         "the plugin blocks it." % (r.id, r.body(),
                                                     " The project way is `%s`." % r.replace if r.replace else "",
                                                     n, ESCALATE_AT))
        return context("PreToolUse", "\n".join(notes))
    finally:
        store.close()


def post_tool_use(data, event="PostToolUse"):
    """The command ran (or ran and failed). Count it against every remind rule it breaks."""
    project = project_dir(data)
    tool, command = data.get("tool_name"), (data.get("tool_input") or {}).get("command", "")
    hit = [r for r in rules.load_all(project) if r.enforce == "remind" and checks.matches(r, tool, command)]
    if not hit:
        return None
    store = Store(project)
    notes = []
    try:
        for r in hit:
            n = store.add_violation(r.id, command)
            if n >= ESCALATE_AT:
                r.fields["enforce"] = "block"
                rules.save(project, r)
                store.event(r.id, "escalated", "reminder broken %d times (last: %s); now blocked" % (n, command))
                notes.append("Project rule %s has now been broken %d times, so the plugin enforces it: the next "
                             "matching command will be blocked%s." % (r.id, n, ", use `%s`" % r.replace if r.replace else ""))
            else:
                store.event(r.id, "violated", "broken %d time(s): %s" % (n, command))
                notes.append("That command broke project rule %s (%d of %d before it gets blocked)."
                             % (r.id, n, ESCALATE_AT))
    finally:
        store.close()
    return context(event, "\n".join(notes))


def post_tool_use_failure(data):
    return post_tool_use(data, "PostToolUseFailure")


def stop(data):
    """Before Claude finishes: a decision spotted this turn and not recorded gets one reminder."""
    if data.get("stop_hook_active"):
        return None
    project = project_dir(data)
    if not os.path.exists(os.path.join(project, ".claude", "nsit", "state.db")):
        return None
    store = Store(project)
    try:
        open_ = store.unrecorded(data.get("session_id"))
        if not open_:
            return None
        store.mark_nudged([p["id"] for p in open_])
    finally:
        store.close()
    return {"decision": "block", "reason": (
        'Not recorded yet: the person\'s message ("%s") looked like a lasting decision or correction, and no '
        "nsit rule was added or updated since. If it is one, record it now with the nsit:learn skill and say so "
        "in one line; if it was a one-off request, finish as you were." % open_[0]["phrase"])}


HANDLERS = {
    "SessionStart": session_start,
    "UserPromptSubmit": user_prompt_submit,
    "PreToolUse": pre_tool_use,
    "PostToolUse": post_tool_use,
    "PostToolUseFailure": post_tool_use_failure,
    "Stop": stop,
}
