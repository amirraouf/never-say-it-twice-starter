"""Rule files: one rule per file in .claude/rules/nsit/<id>.md, which Claude Code loads natively.

File shape (the frontmatter is the small YAML subset nsit writes; every value is JSON-quoted, which is
also valid YAML, so Claude Code always parses `paths`):

    ---
    paths:
      - "api/**"
    nsit:
      id: "api-envelope"
      who: "Sam Rivera"
      ...
    ---
    API handlers return {ok, data} envelopes (Sam Rivera, 2026-12-07: clients parse one shape).

Claude Code reads only `paths`; the `nsit:` block is ignored by it and holds provenance and enforcement.
"""
import json
import os
import re

RULES_DIR = os.path.join(".claude", "rules", "nsit")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")

# Order fields are written in. `text` is the rule itself and lives in the body, not the frontmatter.
FIELDS = ("id", "who", "when", "why", "said", "enforce", "match_tool", "match_pattern", "replace",
          "expires_kind", "expires_value")
EXPIRY_KINDS = ("tag", "date", "file_absent", "file_exists", "merged_branch")
ENFORCE = ("remind", "block")


class Rule:
    def __init__(self, path=None, paths=None, text="", **fields):
        self.path = path
        self.paths = list(paths or [])
        self.text = text
        self.fields = {k: fields.get(k) or "" for k in FIELDS}
        self.fields["enforce"] = self.fields["enforce"] or "remind"

    def __getattr__(self, name):
        if name in FIELDS:
            return self.fields[name]
        raise AttributeError(name)

    def expiry_phrase(self):
        kind, value = self.expires_kind, self.expires_value
        return {
            "tag": "until tag %s exists" % value,
            "date": "until %s" % value,
            "file_absent": "until %s is removed" % value,
            "file_exists": "until %s exists" % value,
            "merged_branch": "until branch %s is merged" % value,
        }.get(kind, "")

    def body(self):
        """The one line Claude sees: the rule, then who/when/why, then when it ends."""
        who_when = ", ".join(x for x in (self.who, self.when) if x)
        prov = who_when + (": " + self.why if self.why else "")
        line = self.text.strip()
        if prov:
            line += " (%s)" % prov
        if self.expires_kind:
            line += " Applies %s." % self.expiry_phrase()
        return line

    def render(self):
        out = ["---"]
        if self.paths:
            out.append("paths:")
            out += ["  - %s" % json.dumps(p) for p in self.paths]
        out.append("nsit:")
        for k in FIELDS:
            if self.fields.get(k):
                out.append("  %s: %s" % (k, json.dumps(self.fields[k])))
        out.append("  text: %s" % json.dumps(self.text))
        out += ["---", self.body(), ""]
        return "\n".join(out)


def _scalar(raw):
    raw = raw.strip()
    if raw.startswith('"'):
        try:
            return json.loads(raw)
        except ValueError:
            return raw.strip('"')
    if raw.startswith("'") and raw.endswith("'"):
        return raw[1:-1].replace("''", "'")
    return raw


def parse(text, path=None):
    """Parse a rule file. Returns a Rule, or None if it is not an nsit rule."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end < 0:
        return None
    front, body = text[3:end].strip("\n"), text[end + 4:].strip()
    paths, fields, section = [], {}, None
    for line in front.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            key, _, rest = line.partition(":")
            section = key.strip()
            if section == "paths" and rest.strip():
                paths = [p.strip() for p in _scalar(rest).split(",") if p.strip()]
            continue
        stripped = line.strip()
        if section == "paths" and stripped.startswith("- "):
            paths.append(_scalar(stripped[2:]))
        elif section == "nsit" and ":" in stripped:
            key, _, rest = stripped.partition(":")
            fields[key.strip()] = _scalar(rest)
    if not fields.get("id"):
        return None
    text_ = fields.pop("text", "") or body
    return Rule(path=path, paths=paths, text=text_, **{k: v for k, v in fields.items() if k in FIELDS})


def rules_dir(project):
    return os.path.join(project, RULES_DIR)


def load_all(project):
    """Every nsit rule in the project, sorted by id."""
    found = []
    d = rules_dir(project)
    for root, _, names in os.walk(d):
        for n in sorted(names):
            if n.endswith(".md"):
                p = os.path.join(root, n)
                try:
                    with open(p) as f:
                        rule = parse(f.read(), p)
                except OSError:
                    continue
                if rule:
                    found.append(rule)
    return sorted(found, key=lambda r: r.id)


def find(project, rule_id):
    for r in load_all(project):
        if r.id == rule_id:
            return r
    return None


def save(project, rule):
    """Write the rule file. Callers redact fields before this."""
    if not rule.path:
        rule.path = os.path.join(rules_dir(project), rule.id + ".md")
    os.makedirs(os.path.dirname(rule.path), exist_ok=True)
    tmp = rule.path + ".tmp"
    with open(tmp, "w") as f:
        f.write(rule.render())
    os.replace(tmp, rule.path)
    return rule.path


def delete(rule):
    try:
        os.remove(rule.path)
    except OSError:
        pass
