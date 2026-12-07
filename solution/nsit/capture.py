"""Spot a decision or correction in what the person typed (job 1), deterministically.

The plugin never decides what the rule is: it only notices the wording and tells Claude, who phrases the
rule and records it through /nsit:learn. Matching is on fixed phrases, so it is cheap and predictable.
"""
import datetime
import re
import subprocess

# Phrases that usually mean "this should hold beyond this message".
TRIGGERS = [
    r"\bfrom now on\b", r"\bgoing forward\b", r"\bfrom today\b", r"\bin future\b", r"\bin the future\b",
    r"\bwe (?:have |'ve )?(?:decided|agreed)\b", r"\b(?:and I|and me|we) agreed\b", r"\bagreed (?:that|on|to)\b",
    r"\bchange of plan\b", r"\bno longer\b", r"\bany more\b", r"\banymore\b",
    r"\b(?:always|never) (?:use|run|call|pass|edit|touch|commit|push|add|put|write|return|deploy)\b",
    r"\bdon'?t (?:ever|use|run|call|touch|edit|commit|push)\b", r"\bdo not (?:use|run|call|touch|edit)\b",
    r"\bstop (?:using|running|calling)\b", r"\bleave [\w./-]+(?: \w+)? alone\b", r"\buntil (?:the |we |it |v?\d)",
    r"\bno,? (?:use|we use|it'?s)\b", r"\bwe use \S+ here\b", r"\bthe rule is\b", r"\bremember (?:that|to)\b",
]
TRIGGER_RE = re.compile("|".join(TRIGGERS), re.I)


def detect(prompt):
    """The phrase that marks `prompt` as a decision or correction, or None."""
    if not prompt or prompt.lstrip().startswith("/"):
        return None  # a slash command, e.g. /nsit:learn itself
    m = TRIGGER_RE.search(prompt)
    return m.group(0) if m else None


def person(project):
    """Who is typing: the project's git user name, the best name we have without asking."""
    try:
        p = subprocess.run(["git", "-C", project, "config", "user.name"], capture_output=True, text=True, timeout=3)
        return p.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def nudge(project, phrase, open_rules, related=()):
    who = person(project)
    today = datetime.date.today().isoformat()
    lines = [
        'The person\'s message contains "%s", which usually marks a decision or correction meant to last '
        "beyond this message. This project keeps those as rules with the nsit:learn skill: who said it, when, "
        "why, the scope and any end condition, replacing an existing rule on the same topic instead of adding a "
        "second one. If it is a lasting decision, recording it is part of handling this message; a one-off "
        "request needs nothing." % phrase,
        "Facts for the record: the person is %s (git user.name); today is %s."
        % (who or "unknown (ask if it matters)", today),
    ]
    if open_rules:
        lines.append("Existing nsit rules: " + "; ".join("%s: %s" % (r.id, r.text) for r in open_rules[:30]))
    if related:
        lines.append("Hand-written instruction lines on a similar topic. Once the nsit rule holds the new "
                     "version, an older or repeated line here is deleted, not rewritten, so one version exists: " +
                     "; ".join('%s:%d "%s"' % (rel, n, line[:160]) for rel, n, line in related))
    return "\n".join(lines)
