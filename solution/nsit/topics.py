"""Keep the instructions clean (job 5): same-topic detection, duplicates and size, deterministically.

Two instruction lines are on the same topic when they share a concrete thing (a command, a flag like FAST=1,
a path) and enough words. This is a heuristic, so nsit only uses it to refuse a second rule on a topic
(`nsit add --distinct` overrides) and to point out lines to merge; it never deletes anything by itself.
"""
import os
import re

from . import rules

MAX_LINES = 200  # the docs' target for a CLAUDE.md
INSTRUCTION_FILES = ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md"))
STOP = set("""a an the and or but if then else when while with without from into onto for to of in on at by as
is are was were be been being it its this that these those there here we you they i me my our your their
do does did done not no never always use using run runs running should must can will just only also any all
every each some more most less than so too very please instead because about after before over under""".split())
WORD = re.compile(r"[A-Za-z0-9_./=:-]+")


def concrete(text):
    """Commands, flags, paths and backticked spans: the things a rule is really about."""
    found = set()
    for span in re.findall(r"`([^`]+)`", text or ""):
        found.add(span.strip().lower())
    for w in WORD.findall(text or ""):
        w = w.strip(".,:;").lower()
        if ("=" in w or "/" in w or re.search(r"\.\w{1,4}$", w)) and len(w) > 2:
            found.add(w)
    return found


def words(text):
    out = set()
    for w in WORD.findall((text or "").lower()):
        w = w.strip(".,:;-")
        if len(w) >= 3 and w not in STOP:
            out.add(w)
    return out


def similar(a, b):
    """Score 0..1 for 'a and b are about the same thing'; 0 when they share nothing concrete or little else."""
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return 0.0
    jac = len(wa & wb) / len(wa | wb)
    shared = concrete(a) & concrete(b)
    if shared and jac >= 0.2:
        return max(jac, 0.5)
    return jac if jac >= 0.5 else 0.0


def same_topic(project, text, exclude_id=None):
    """Existing nsit rules that look like the same topic as `text`, best first."""
    scored = [(similar(text, r.text), r) for r in rules.load_all(project) if r.id != exclude_id]
    return [r for s, r in sorted(scored, key=lambda x: -x[0]) if s > 0]


def instruction_lines(project):
    """[(relpath, lineno, line)] for non-nsit instruction files: CLAUDE.md files and other .claude/rules."""
    out = []
    paths = [p for p in INSTRUCTION_FILES if os.path.exists(os.path.join(project, p))]
    rules_root = os.path.join(project, ".claude", "rules")
    for root, _, names in os.walk(rules_root):
        if os.path.abspath(root).startswith(os.path.abspath(rules.rules_dir(project))):
            continue
        paths += [os.path.relpath(os.path.join(root, n), project) for n in sorted(names) if n.endswith(".md")]
    for rel in paths:
        try:
            with open(os.path.join(project, rel), errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            continue
        in_front = bool(lines) and lines[0].strip() == "---"
        in_comment = False
        for i, line in enumerate(lines, 1):
            if in_front:
                if i > 1 and line.strip() == "---":
                    in_front = False
                continue
            # Claude Code strips block-level HTML comments before Claude reads the file, so skip them too.
            stripped = line.strip()
            if in_comment or stripped.startswith("<!--"):
                in_comment = "-->" not in stripped
                continue
            out.append((rel, i, line))
    return out


def related_lines(project, text, limit=5):
    """Lines in CLAUDE.md and other instruction files on the same topic as `text`."""
    hits = []
    for rel, n, line in instruction_lines(project):
        s = similar(text, line)
        if s > 0 and line.strip() and not line.lstrip().startswith("#"):
            hits.append((s, rel, n, line.strip()))
    return [(rel, n, line) for _, rel, n, line in sorted(hits, key=lambda h: -h[0])[:limit]]


def hygiene(project):
    """Problems with the instruction files: [(key, sentence)]. The key is stable, to report each once."""
    problems = []
    seen = {}
    for rel, n, line in instruction_lines(project):
        norm = " ".join(line.lower().split()).strip("-* ")
        if len(norm) < 20:
            continue
        if norm in seen:
            first = seen[norm]
            problems.append(("dup:%s:%s" % (rel, norm[:60]),
                             "%s line %d repeats %s line %d: \"%s\"" % (rel, n, first[0], first[1], line.strip()[:120])))
        else:
            seen[norm] = (rel, n)
    counts = {}
    for rel, _, _ in instruction_lines(project):
        counts[rel] = counts.get(rel, 0) + 1
    for rel, total in counts.items():
        if total > MAX_LINES:
            problems.append(("size:%s" % rel, "%s has %d lines; the target is under %d, so split it into scoped "
                                              ".claude/rules files or drop lines that no longer matter" % (rel, total, MAX_LINES)))
    for r in rules.load_all(project):
        for rel, n, line in related_lines(project, r.text, limit=2):
            problems.append(("overlap:%s:%s:%s" % (r.id, rel, " ".join(line.split())[:60]),
                             "%s line %d (\"%s\") is on the same topic as nsit rule %s (\"%s\"); two versions of "
                             "a rule can disagree, so keep one" % (rel, n, line[:120], r.id, r.text)))
    return problems
