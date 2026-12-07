"""Keep the rule set true: retire expired rules, fix or flag stale ones (job 2).

Runs at SessionStart and UserPromptSubmit, and from `nsit check`. Returns plain-sentence notes for Claude.
"""
from . import checks, rules
from .redact import redact
from .store import Store


def run(project, store=None, repeat_flags=True):
    """repeat_flags=False reports a stale problem only the first time it is seen."""
    all_rules = rules.load_all(project)
    if not all_rules:
        return []
    own = store is None
    store = store or Store(project)
    notes = []
    try:
        for rule in all_rules:
            reason = checks.expired(project, rule)
            if reason:
                rules.delete(rule)
                store.event(rule.id, "expired", reason, {"text": rule.text, "said": rule.said})
                # Claude Code may have loaded the rule file at session start before this hook deleted it,
                # so say plainly that any copy of it in context is out of date.
                notes.append('nsit retired rule %s ("%s"): %s, so it no longer applies. Its text may still '
                             "appear in the project instructions loaded for this session; that copy is out of "
                             "date and the work it held back can go ahead." % (rule.id, rule.text, reason))
                continue
            notes += _stale(project, store, rule, repeat_flags)
    finally:
        if own:
            store.close()
    return notes


def _stale(project, store, rule, repeat_flags=True):
    notes = []
    problems = checks.stale_refs(project, rule)
    if not problems:
        return notes
    fixed = [(ref, new) for ref, _, new in problems if new]
    if fixed:
        before = rule.text
        for ref, new in fixed:
            rule.text = rule.text.replace(ref, new)
            rule.fields["replace"] = (rule.replace or "").replace(ref, new)
            pattern = rule.match_pattern or ""
            for old_s, new_s in ((ref, new), (checks._norm(ref), checks._norm(new))):
                pattern = pattern.replace(old_s.replace(".", "\\."), new_s.replace(".", "\\."))
            rule.fields["match_pattern"] = pattern
        rule.text = redact(rule.text, project)
        rules.save(project, rule)
        reason = "; ".join("%s was renamed to %s" % (ref, new) for ref, new in fixed)
        store.event(rule.id, "stale-fixed", reason, {"before": before, "after": rule.text})
        notes.append('nsit updated rule %s because the code moved (%s). It now reads: "%s"'
                     % (rule.id, reason, rule.text))
    flagged = [(ref, problem) for ref, problem, new in problems if not new]
    if flagged:
        logged = {e["reason"] for e in store.events(rule.id, "stale")}
        for ref, problem in flagged:
            if problem not in logged:
                store.event(rule.id, "stale", problem)
        if not repeat_flags:
            flagged = [(ref, problem) for ref, problem in flagged if problem not in logged]
    if flagged:
        notes.append('nsit found rule %s ("%s") out of date: %s. That part should not be followed as written; '
                     "confirm the current way with the user, then fix the rule with /nsit:learn."
                     % (rule.id, rule.text, "; ".join(p for _, p in flagged)))
    return notes
