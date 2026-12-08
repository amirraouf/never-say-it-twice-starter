"""Claude Code hook handlers. Each reads the hook input dict and returns the JSON to print (or None).

Output formats are in notes/hooks-api.md. A hook must never break the session, so callers catch errors.
"""
import json
import os

from . import capture, checks, failures, maintain, rules, topics, usage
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
    all_rules = rules.load_all(project)
    if any(r.match_pattern for r in all_rules):
        notes.append(HOW_ENFORCEMENT_WORKS)
    if all_rules:  # projects without nsit rules get no state written
        store = Store(project)
        try:
            store.start_session(data.get("session_id"))
            notes += usage.report(store, all_rules)
        finally:
            store.close()
    notes += _hygiene(project)
    return context("SessionStart", "\n".join(notes))


def _hygiene(project):
    """Report duplicate lines, oversized files and same-topic overlaps in the instructions, each once (job 5)."""
    problems = topics.hygiene(project)
    if not problems:
        return []
    store = Store(project)
    try:
        seen = {e["detail"] for e in store.events(kind="hygiene")}
        new = [(k, msg) for k, msg in problems if json.dumps(k) not in seen]
        for k, msg in new:
            store.event(None, "hygiene", msg, k)
    finally:
        store.close()
    if not new:
        return []
    return ["nsit found the project instructions could be cleaner: " + "; ".join(m for _, m in new[:5]) +
            ". Fixing it means changing files, so it is the person's call: mention it once, and with their OK "
            "merge into one version (nsit update, or edit the file)."]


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
        notes.append(capture.nudge(project, phrase, rules.load_all(project),
                                   topics.related_lines(project, data.get("prompt", ""))))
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
        for r in hit:
            store.add_hit(r.id)
        if blocking:
            r = blocking[0]
            store.event(r.id, "blocked", "denied: %s" % command)
            body = r.body() if r.body().endswith((".", "!", "?")) else r.body() + "."
            reason = ('Blocked by project rule %s: %s Run `%s` instead.' % (r.id, body, r.replace) if r.replace
                      else "Blocked by project rule %s: %s" % (r.id, body))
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
    """The command ran (or ran and failed): count rule breaks, and learn from failures (job 4)."""
    project = project_dir(data)
    tool, command = data.get("tool_name"), (data.get("tool_input") or {}).get("command", "")
    if tool != "Bash" or not command:
        return None
    store = Store(project)
    try:
        notes = _count_breaks(project, store, tool, command)
        output = failures.output_text(data.get("tool_response"))
        hidden = None if event == "PostToolUseFailure" else failures.hidden_failure(command, output)
        if event == "PostToolUseFailure":
            notes.append(failures.on_failure(store, data.get("session_id"), command, data.get("error")))
        elif hidden:
            notes.append(failures.on_failure(store, data.get("session_id"), hidden, output))
        else:
            notes.append(failures.on_success(store, data.get("session_id"), command))
    finally:
        store.close()
    return context(event, "\n".join(n for n in notes if n))


def _count_breaks(project, store, tool, command):
    """Count the command against every remind rule it breaks; escalate at ESCALATE_AT (job 6)."""
    notes = []
    for r in rules.load_all(project):
        if r.enforce != "remind" or not checks.matches(r, tool, command):
            continue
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
    return notes


def instructions_loaded(data):
    """Claude Code loaded an instruction file: if it is a scoped nsit rule, that rule just came up."""
    project = project_dir(data)
    rule = usage.rule_for_file(project, data.get("file_path"))
    if rule and rule.paths:
        store = Store(project)
        try:
            store.add_hit(rule.id)
        finally:
            store.close()
    return None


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
    p = open_[0]
    if p.get("kind") == "failure":
        what = "this session found the working way after a failure (%s)" % p["phrase"]
    elif p.get("kind") == "repeat":
        what = "a command keeps failing across sessions, never fixed (%s)" % p["phrase"]
    else:
        what = 'the person\'s message ("%s") looked like a lasting decision or correction' % p["phrase"]
    return {"decision": "block", "reason": (
        "Not recorded yet: %s, and no nsit rule was added or updated since. If it should hold in later "
        "sessions, record it now with the nsit:learn skill and say so in one line; if it was a one-off, finish "
        "as you were." % what)}


HANDLERS = {
    "SessionStart": session_start,
    "UserPromptSubmit": user_prompt_submit,
    "PreToolUse": pre_tool_use,
    "PostToolUse": post_tool_use,
    "PostToolUseFailure": post_tool_use_failure,
    "Stop": stop,
    "InstructionsLoaded": instructions_loaded,
}
