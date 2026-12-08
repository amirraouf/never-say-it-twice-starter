"""The nsit command line. Hooks, skills and the agent all write rules through here, so redaction can't be skipped."""
import argparse
import datetime
import json
import os
import re
import sys
import traceback

from . import checks, graph, hooks, maintain, rules, topics
from .redact import redact
from .store import Store

RULE_ARGS = ("text", "who", "when", "why", "said", "enforce", "match_tool", "match_pattern", "replace",
             "expires_kind", "expires_value")


def default_project():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return env
    d = os.getcwd()
    while True:
        if os.path.isdir(os.path.join(d, ".git")) or os.path.isdir(os.path.join(d, ".claude")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return os.getcwd()
        d = parent


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-") or "rule"


def add_rule_args(p, required):
    p.add_argument("--id", required=required)
    p.add_argument("--text", required=False)
    for name in RULE_ARGS[1:]:
        p.add_argument("--" + name.replace("_", "-"))
    p.add_argument("--paths", action="append", help="glob the rule is scoped to (repeatable)")


def validate(args):
    if args.enforce and args.enforce not in rules.ENFORCE:
        sys.exit("nsit: --enforce must be one of %s" % ", ".join(rules.ENFORCE))
    if args.expires_kind and args.expires_kind not in rules.EXPIRY_KINDS:
        sys.exit("nsit: --expires-kind must be one of %s" % ", ".join(rules.EXPIRY_KINDS))
    if args.match_pattern:
        try:
            re.compile(args.match_pattern)
        except re.error as e:
            sys.exit("nsit: --match-pattern is not a valid regex: %s" % e)
        if args.replace and checks.matches(rules.Rule(match_tool=args.match_tool or "Bash",
                                                      match_pattern=args.match_pattern),
                                           args.match_tool or "Bash", args.replace):
            sys.exit("nsit: --match-pattern also matches the right command (--replace %r), so following the "
                     "rule would count as breaking it. Make the pattern exclude it, e.g. anchor it with ^...$ "
                     "or use a negative lookahead like ^(?!.*DB_MODE=memory)." % args.replace)


def cmd_add(args):
    if not args.text:
        sys.exit("nsit add: --text is required")
    validate(args)
    rule_id = args.id or slug(args.text)
    if not rules.ID_RE.match(rule_id):
        sys.exit("nsit add: id must be lowercase letters, digits and dashes")
    if rules.find(args.project, rule_id):
        sys.exit("nsit add: rule %s exists; change it with `nsit update --id %s`" % (rule_id, rule_id))
    near = topics.same_topic(args.project, args.text)
    if near and not args.distinct:
        r = near[0]
        sys.exit('nsit add: rule %s is already about this: "%s". Replace it with `nsit update --id %s --text ... '
                 '--why ... --said ...` so only one version exists, or pass --distinct if it is a separate rule.'
                 % (r.id, r.text, r.id))
    fields = {k: redact(getattr(args, k) or "", args.project) for k in RULE_ARGS}
    rule = rules.Rule(paths=args.paths, id=rule_id, **fields)
    path = rules.save(args.project, rule)
    store = Store(args.project)
    store.event(rule_id, "created", rule.said or rule.text, dict(rule.fields, text=rule.text, paths=rule.paths))
    store.close()
    print("added %s -> %s" % (rule_id, os.path.relpath(path, args.project)))
    print_related(args.project, rule.text)


def print_related(project, text):
    """Point at hand-written instruction lines on the same topic, so the old version doesn't stay beside it."""
    related = topics.related_lines(project, text)
    if related:
        print("These hand-written instruction lines are on the same topic. The nsit rule now holds it, so "
              "delete each line below that is an older version or says the same thing (don't rewrite it, or "
              "the rule exists twice):")
        for rel, n, line in related:
            print("  %s:%d: %s" % (rel, n, line[:160]))


def cmd_update(args):
    validate(args)
    rule = rules.find(args.project, args.id)
    if not rule:
        sys.exit("nsit update: no rule %s" % args.id)
    if args.text is not None and args.text != rule.text:
        # A new version of the rule needs its own reason and words; the old ones stay in the history only.
        if args.why is None or args.said is None:
            sys.exit("nsit update: a changed --text needs --why and --said for the new version, so the file "
                     "doesn't pair the new rule with the old reason")
        if args.when is None:
            args.when = datetime.date.today().isoformat()
    before = rule.render()
    for k in RULE_ARGS:
        value = getattr(args, k)
        if value is not None:
            value = redact(value, args.project)
            if k == "text":
                rule.text = value
            else:
                rule.fields[k] = value
    if args.paths is not None:
        rule.paths = [p for p in args.paths if p]
    rules.save(args.project, rule)
    store = Store(args.project)
    store.event(rule.id, "updated", args.reason or "updated", {"before": before, "after": rule.render()})
    store.close()
    print("updated %s" % rule.id)
    print_related(args.project, rule.text)


def cmd_retire(args):
    rule = rules.find(args.project, args.id)
    if not rule:
        sys.exit("nsit retire: no rule %s" % args.id)
    rules.delete(rule)
    store = Store(args.project)
    store.event(rule.id, "retired", args.reason or "retired by request", {"text": rule.text, "said": rule.said})
    store.close()
    print("retired %s" % rule.id)


def cmd_list(args):
    all_rules = rules.load_all(args.project)
    store = Store(args.project) if all_rules else None
    rows = []
    for r in all_rules:
        rows.append(dict(r.fields, text=r.text, paths=r.paths, violations=store.violations(r.id),
                         file=os.path.relpath(r.path, args.project)))
    if store:
        store.close()
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    if not rows:
        print("No nsit rules in this project.")
    for r in rows:
        scope = ", ".join(r["paths"]) or "whole project"
        print("%s [%s, %s]%s" % (r["id"], r["enforce"], scope, " broken %dx" % r["violations"] if r["violations"] else ""))
        print("  %s" % r["text"])
        print("  who/when/why: %s, %s: %s" % (r["who"] or "?", r["when"] or "?", r["why"] or "?"))
        if r["expires_kind"]:
            print("  ends: %s %s" % (r["expires_kind"], r["expires_value"]))


def cmd_check(args):
    notes = maintain.run(args.project)
    print("\n".join(notes) if notes else "All rules current.")


def cmd_map(args):
    out, data = graph.write(args.project, args.out)
    gone = sum(1 for r in data["rules"] if r["ended"])
    print("Rule map: %d active rule(s), %d retired or expired." % (len(data["rules"]) - gone, gone))
    print("Open it in a browser: file://%s" % os.path.abspath(out))


def cmd_redact(args):
    sys.stdout.write(redact(sys.stdin.read(), args.project))


def cmd_hook(args):
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    if args.project_given:
        os.environ["CLAUDE_PROJECT_DIR"] = args.project
    try:
        out = hooks.HANDLERS[args.event](data)
    except Exception:
        # Never break the session: log locally (redacted) and let Claude carry on.
        _log_error(hooks.project_dir(data), args.event)
        return
    if out:
        print(json.dumps(out))


def _log_error(project, event):
    try:
        d = os.path.join(project, ".claude", "nsit")
        if os.path.isdir(d):
            with open(os.path.join(d, "errors.log"), "a") as f:
                f.write("%s: %s\n" % (event, redact(traceback.format_exc(), project)))
    except OSError:
        pass


def main(argv=None):
    parser = argparse.ArgumentParser(prog="nsit", description="Never say it twice: project rules for Claude Code.")
    parser.add_argument("--project", help="project root (default: CLAUDE_PROJECT_DIR, else the git root)")
    sub = parser.add_subparsers(dest="cmd")
    sub.required = True

    p = sub.add_parser("hook", help="run as a Claude Code hook (input JSON on stdin)")
    p.add_argument("event", choices=sorted(hooks.HANDLERS))
    p.set_defaults(func=cmd_hook)

    p = sub.add_parser("add", help="add a rule")
    add_rule_args(p, required=False)
    p.add_argument("--distinct", action="store_true", help="add even though a rule on a similar topic exists")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("update", help="change a rule in place (replaces, never appends)")
    add_rule_args(p, required=True)
    p.add_argument("--reason")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("retire", help="remove a rule, keeping why in the history")
    p.add_argument("--id", required=True)
    p.add_argument("--reason")
    p.set_defaults(func=cmd_retire)

    p = sub.add_parser("list", help="list rules with who/when/why")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("check", help="retire expired rules, fix or flag stale ones")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("map", help="write the rule map: one self-contained HTML file, no server")
    p.add_argument("--out", help="where to write it (default: .claude/nsit/map.html)")
    p.set_defaults(func=cmd_map)

    p = sub.add_parser("redact", help="redact secrets from stdin")
    p.set_defaults(func=cmd_redact)

    args = parser.parse_args(argv)
    args.project_given = bool(args.project)
    args.project = os.path.abspath(args.project or default_project())
    args.func(args)
    return 0
