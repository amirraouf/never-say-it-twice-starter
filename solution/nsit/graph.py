"""The rule map: one self-contained HTML file showing every rule, where it applies, what checks it and when it
ends, with each rule's history. Read-only. No server and no network: the page has no external links, and
everything it shows is read from the rule files and state.db, then redacted once more before it is written.

Columns: scope (whole project, or a path glob) -> rule -> command check (pattern, remind or deny) -> end
condition. Rules that were retired or expired are rebuilt from their history and shown faded.
"""
import json
import os

from . import checks, rules, usage
from .redact import redact
from .store import STATE_DIR, Store

MAP_FILE = "map.html"


def _gone_rules(store, active_ids):
    """Rules no longer on disk, rebuilt from their events: (Rule, last event)."""
    by_id = {}
    for e in store.events():
        if e["rule_id"]:
            by_id.setdefault(e["rule_id"], []).append(e)
    gone = []
    for rule_id, evs in by_id.items():
        if rule_id in active_ids or evs[-1]["kind"] not in ("retired", "expired"):
            continue
        rule = None
        for e in evs:
            detail = json.loads(e["detail"]) if e["detail"] else {}
            if e["kind"] == "created" and isinstance(detail, dict):
                fields = {k: v for k, v in detail.items() if k in rules.FIELDS}
                rule = rules.Rule(paths=detail.get("paths"), text=detail.get("text", ""), **fields)
            elif e["kind"] == "updated" and isinstance(detail, dict) and detail.get("after"):
                rule = rules.parse(detail["after"]) or rule
        if rule is None:  # created before nsit kept details: show what the last event knew
            detail = json.loads(evs[-1]["detail"] or "{}")
            rule = rules.Rule(id=rule_id, text=detail.get("text", ""), said=detail.get("said", ""))
        gone.append((rule, evs[-1]))
    return gone


def _row(project, store, rule, status, ended=None):
    stale = [] if ended else [p for _, p, _ in checks.stale_refs(project, rule)]
    return {
        "id": rule.id, "text": rule.text, "status": status,
        "who": rule.who, "when": rule.when, "why": rule.why, "said": rule.said,
        "enforce": rule.enforce, "paths": rule.paths,
        "file": os.path.relpath(rule.path, project) if rule.path else None,
        "match_pattern": rule.match_pattern, "replace": rule.replace,
        "expiry": rule.expiry_phrase(),
        # Met but not yet retired: the next session start (or prompt) retires it.
        "expiry_met": None if ended else checks.expired(project, rule),
        "ended": ended,
        "stale": stale,
        "violations": store.violations(rule.id),
        "hits": store.hits(rule.id)["count"], "last_hit": store.hits(rule.id)["last_seen"],
        "measurable": usage.measurable(rule),
        "idle": not ended and any(e["kind"] == "idle" for e in store.events(rule.id)[-1:]),
        "events": [{"ts": e["ts"], "kind": e["kind"], "reason": e["reason"]} for e in store.events(rule.id)],
    }


def collect(project):
    store = Store(project)
    try:
        active = rules.load_all(project)
        rows = [_row(project, store, r, r.enforce) for r in active]
        for rule, last in _gone_rules(store, {r.id for r in active}):
            rows.append(_row(project, store, rule, last["kind"], ended="%s %s: %s" % (
                last["kind"], last["ts"][:10], last["reason"])))
        notes = [{"ts": e["ts"], "reason": e["reason"]} for e in store.events()
                 if e["kind"] in ("hygiene", "keeps-failing")]
    finally:
        store.close()
    return _redacted({"project": os.path.basename(project.rstrip(os.sep)), "rules": rows, "notes": notes},
                     project)


def _redacted(value, project):
    """Everything kept was redacted when written; redact again in case a rule file was edited by hand."""
    if isinstance(value, str):
        return redact(value, project)
    if isinstance(value, list):
        return [_redacted(v, project) for v in value]
    if isinstance(value, dict):
        return {k: _redacted(v, project) for k, v in value.items()}
    return value


def write(project, out=None):
    data = collect(project)
    out = out or os.path.join(project, STATE_DIR, MAP_FILE)
    # "<" is escaped so no rule text can close the <script> block it sits in.
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", blob))
    os.replace(tmp, out)
    return out, data


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>nsit rule map</title>
<style>
:root {
  --bg: #f7f7f5; --panel: #ffffff; --ink: #1d1d1b; --muted: #6b6b66; --line: #d9d9d3;
  --remind: #2f6fb3; --block: #b3372f; --ended: #9a9a93; --scope: #4a7a3d; --check: #8a5a12; --ends: #6a4c9c;
  --warn: #b37a00; --hover: #eeeeea;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #161615; --panel: #1f1f1d; --ink: #ecece8; --muted: #a2a29b; --line: #3a3a36;
    --remind: #6ea6e0; --block: #e9746b; --ended: #77776f; --scope: #8cc27b; --check: #e0b060; --ends: #b597e6;
    --warn: #e6b23c; --hover: #2a2a27;
  }
}
:root[data-theme="dark"] {
  --bg: #161615; --panel: #1f1f1d; --ink: #ecece8; --muted: #a2a29b; --line: #3a3a36;
  --remind: #6ea6e0; --block: #e9746b; --ended: #77776f; --scope: #8cc27b; --check: #e0b060; --ends: #b597e6;
  --warn: #e6b23c; --hover: #2a2a27;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink);
       font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
header, main { max-width: 1480px; margin: 0 auto; padding: 16px; }
h1 { font-size: 20px; margin: 8px 0 4px; }
.sub { color: var(--muted); margin: 0; }
.stats { display: flex; flex-wrap: wrap; gap: 8px 20px; margin-top: 12px; }
.stat b { font-size: 18px; margin-right: 4px; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 10px; color: var(--muted); font-size: 12px; }
.sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
main { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 16px; align-items: start; }
@media (max-width: 900px) { main { grid-template-columns: minmax(0, 1fr); } }
.card { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; }
.graph { overflow-x: auto; padding: 8px 0; }
svg { display: block; }
.cols text.colhead { fill: var(--muted); font-size: 11px; letter-spacing: .06em; text-transform: uppercase; }
.node rect { fill: var(--panel); stroke-width: 1.5; }
.node text { fill: var(--ink); font-size: 12px; }
.node text.small { fill: var(--muted); font-size: 11px; }
.node.rule { cursor: pointer; }
.node.rule:hover rect { fill: var(--hover); }
.node.rule:focus { outline: none; }
.node.rule:focus rect, .node.sel rect { stroke-width: 3; }
.node.gone { opacity: .55; }
.edge { fill: none; stroke: var(--line); stroke-width: 1.5; }
.edge.hi { stroke: var(--muted); stroke-width: 2; }
.detail { padding: 16px; position: sticky; top: 12px; }
.detail h2 { font-size: 15px; margin: 0 0 6px; word-break: break-word; }
.detail .empty { color: var(--muted); }
.badge { display: inline-block; font-size: 11px; padding: 1px 7px; border-radius: 10px; color: #fff; margin-right: 6px; }
dl { margin: 12px 0 0; }
dt { color: var(--muted); font-size: 12px; margin-top: 10px; }
dd { margin: 2px 0 0; word-break: break-word; }
code { font: 12px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace; background: var(--hover); padding: 1px 4px; border-radius: 3px; }
ol.events { padding-left: 18px; margin: 4px 0 0; }
ol.events li { margin: 4px 0; }
ol.events .k { font-weight: 600; }
ol.events .t { color: var(--muted); font-size: 12px; }
.warn { color: var(--warn); }
.notes { grid-column: 1 / -1; padding: 12px 16px; }
.notes h3 { font-size: 13px; margin: 0 0 6px; }
.notes ul { margin: 0; padding-left: 18px; color: var(--muted); }
.none { padding: 40px 16px; text-align: center; color: var(--muted); }
</style>
</head>
<body>
<header>
  <h1 id="title">nsit rule map</h1>
  <p class="sub">What this project agreed, where it applies, what checks it and when it ends. Click a rule for its history.</p>
  <div class="stats" id="stats"></div>
  <div class="legend">
    <span><i class="sw" style="background:var(--scope)"></i>where it loads</span>
    <span><i class="sw" style="background:var(--remind)"></i>reminder</span>
    <span><i class="sw" style="background:var(--block)"></i>blocks the command</span>
    <span><i class="sw" style="background:var(--check)"></i>command check</span>
    <span><i class="sw" style="background:var(--ends)"></i>ends when</span>
    <span><i class="sw" style="background:var(--ended)"></i>retired or expired</span>
  </div>
</header>
<main>
  <div class="card graph" id="graph"></div>
  <aside class="card detail" id="detail"><p class="empty">Select a rule to see who decided it, when, why, and everything that happened to it since.</p></aside>
  <div class="card notes" id="notes" hidden></div>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
  var data = JSON.parse(document.getElementById("data").textContent);
  var SVG = "http://www.w3.org/2000/svg";
  var COL_W = 210, GAP = 44, NODE_H = 46, ROW = 62, TOP = 34, PAD = 16;
  var COLOUR = { remind: "var(--remind)", block: "var(--block)", retired: "var(--ended)", expired: "var(--ended)" };

  document.getElementById("title").textContent = "nsit rule map: " + data.project;
  var active = data.rules.filter(function (r) { return !r.ended; });
  var stats = [
    [active.length, "active rules"],
    [active.filter(function (r) { return r.status === "block"; }).length, "blocking"],
    [data.rules.length - active.length, "retired or expired"],
    [data.rules.reduce(function (n, r) { return n + r.violations; }, 0), "times broken"],
    [active.filter(function (r) { return r.stale.length || r.expiry_met || r.idle; }).length, "need attention"]
  ];
  var statsEl = document.getElementById("stats");
  stats.forEach(function (s) {
    var d = el("span", "stat"); var b = el("b"); b.textContent = s[0];
    d.appendChild(b); d.appendChild(document.createTextNode(s[1])); statsEl.appendChild(d);
  });

  function el(tag, cls) { var e = document.createElement(tag); if (cls) e.className = cls; return e; }
  function sv(tag, attrs) {
    var e = document.createElementNS(SVG, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  function clip(s, n) { s = s || ""; return s.length > n ? s.slice(0, n - 1) + "…" : s; }

  var graph = document.getElementById("graph");
  if (!data.rules.length) {
    var none = el("p", "none");
    none.textContent = "No rules yet. They appear here once Claude records one with /nsit:learn.";
    graph.appendChild(none);
  } else {
    draw();
  }

  function draw() {
    var order = active.concat(data.rules.filter(function (r) { return r.ended; }));
    var scopes = {}, scopeList = [];
    order.forEach(function (r, i) {
      (r.paths.length ? r.paths : ["*"]).forEach(function (p) {
        if (!scopes[p]) { scopes[p] = { key: p, rows: [] }; scopeList.push(scopes[p]); }
        scopes[p].rows.push(i);
      });
    });
    var x = function (c) { return PAD + c * (COL_W + GAP); };
    var y = function (i) { return TOP + i * ROW; };
    var width = x(4) - GAP + PAD, height = y(order.length) + PAD;
    var svg = sv("svg", { width: width, height: height, viewBox: "0 0 " + width + " " + height,
                          role: "img", "aria-label": "Rule map" });
    var heads = sv("g", { "class": "cols" });
    ["Where it loads", "Rule", "Command check", "Ends when"].forEach(function (h, c) {
      var t = sv("text", { x: x(c), y: 18, "class": "colhead" }); t.textContent = h; heads.appendChild(t);
    });
    svg.appendChild(heads);
    var edges = sv("g", {}), nodes = sv("g", {});
    svg.appendChild(edges); svg.appendChild(nodes);
    var ruleEdges = {}, byId = {};

    function edge(c1, y1, c2, y2, ids) {
      var x1 = x(c1) + COL_W, x2 = x(c2), m = (x1 + x2) / 2;
      var p = sv("path", { "class": "edge", d: "M" + x1 + "," + (y1 + NODE_H / 2) + " C" + m + "," + (y1 + NODE_H / 2) +
                           " " + m + "," + (y2 + NODE_H / 2) + " " + x2 + "," + (y2 + NODE_H / 2) });
      edges.appendChild(p);
      ids.forEach(function (id) { (ruleEdges[id] = ruleEdges[id] || []).push(p); });
    }
    function box(c, top, colour, line1, line2, cls) {
      var g = sv("g", { "class": "node " + (cls || "") });
      g.appendChild(sv("rect", { x: x(c), y: top, width: COL_W, height: NODE_H, rx: 6, stroke: colour }));
      g.appendChild(sv("rect", { x: x(c), y: top, width: 5, height: NODE_H, rx: 2, fill: colour, stroke: "none" }));
      var t1 = sv("text", { x: x(c) + 14, y: top + 19 }); t1.textContent = clip(line1, 28); g.appendChild(t1);
      if (line2) { var t2 = sv("text", { x: x(c) + 14, y: top + 36, "class": "small" }); t2.textContent = clip(line2, 31); g.appendChild(t2); }
      var title = sv("title", {}); title.textContent = line1 + (line2 ? "\n" + line2 : ""); g.appendChild(title);
      nodes.appendChild(g);
      return g;
    }

    // Each scope sits level with the middle of its rules, pushed down when it would overlap the one above.
    scopeList.forEach(function (s) { s.want = y(s.rows.reduce(function (a, b) { return a + b; }, 0) / s.rows.length); });
    scopeList.sort(function (a, b) { return a.want - b.want; });
    var floor = -Infinity;
    scopeList.forEach(function (s) { s.top = Math.max(s.want, floor); floor = s.top + NODE_H + 12; });
    height = Math.max(height, floor + PAD);
    svg.setAttribute("height", height); svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    scopeList.forEach(function (s) {
      var top = s.top;
      var all = s.rows.every(function (i) { return order[i].ended; });
      box(0, top, "var(--scope)", s.key === "*" ? "Whole project" : s.key,
          s.key === "*" ? "loads every session" : "loads when Claude touches it", all ? "gone" : "");
      s.rows.forEach(function (i) { edge(0, top, 1, y(i), [order[i].id + "#" + i]); });
    });

    order.forEach(function (r, i) {
      var key = r.id + "#" + i, colour = COLOUR[r.status] || "var(--remind)";
      var flag = r.ended ? r.status : r.stale.length ? "stale: " + r.stale[0] : r.expiry_met ? "ends at next start" :
                 r.idle ? "quiet: never comes up" :
                 r.violations ? "broken " + r.violations + "x" : r.status === "block" ? "blocking" : "";
      var g = box(1, y(i), colour, r.text || r.id, r.id + (flag ? " · " + flag : ""), "rule" + (r.ended ? " gone" : ""));
      g.setAttribute("tabindex", "0");
      g.setAttribute("role", "button");
      if (!byId[r.id]) byId[r.id] = function () { select(r, g, key); };
      g.addEventListener("click", function () { select(r, g, key); });
      g.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(r, g, key); } });
      if (r.match_pattern) {
        var how = r.status === "block" ? "denies" : "reminds, counts breaks";
        box(2, y(i), r.status === "block" ? "var(--block)" : "var(--check)", "Bash: /" + r.match_pattern + "/",
            how + (r.replace ? "; use " + r.replace : ""), r.ended ? "gone" : "");
        edge(1, y(i), 2, y(i), [key]);
      }
      if (r.expiry) {
        var state = r.status === "expired" ? "met" : r.ended ? "retired by hand before that" :
                    r.expiry_met ? "met now: " + r.expiry_met : "not met yet";
        box(3, y(i), "var(--ends)", r.expiry.replace(/^until (\d)/, "on $1").replace(/^until /, ""), state, r.ended ? "gone" : "");
        edge(r.match_pattern ? 2 : 1, y(i), 3, y(i), [key]);
      }
    });
    graph.appendChild(svg);
    // map.html#<rule-id> opens with that rule selected.
    var want = decodeURIComponent(location.hash.slice(1));
    if (byId[want]) byId[want]();

    var current = null;
    function select(r, g, key) {
      if (current) {
        current.g.classList.remove("sel");
        (ruleEdges[current.key] || []).forEach(function (p) { p.classList.remove("hi"); });
      }
      current = { g: g, key: key };
      g.classList.add("sel");
      (ruleEdges[key] || []).forEach(function (p) { p.classList.add("hi"); });
      showDetail(r);
    }
  }

  function showDetail(r) {
    var d = document.getElementById("detail");
    d.textContent = "";
    var badge = el("span", "badge"); badge.textContent = r.ended ? r.status : r.status === "block" ? "blocks" : "reminds";
    badge.style.background = COLOUR[r.status] || "var(--remind)";
    var h = el("h2"); h.appendChild(badge); h.appendChild(document.createTextNode(r.id));
    d.appendChild(h);
    var p = el("p"); p.textContent = r.text; d.appendChild(p);
    var dl = el("dl");
    function item(label, value, cls) {
      if (!value) return;
      var dt = el("dt"); dt.textContent = label; dl.appendChild(dt);
      var dd = el("dd", cls); if (typeof value === "string") dd.textContent = value; else dd.appendChild(value);
      dl.appendChild(dd);
    }
    function code(s) { var c = el("code"); c.textContent = s; return c; }
    item("Who", r.who);
    item("When", r.when);
    item("Why", r.why);
    item("Their words", r.said ? "“" + r.said + "”" : "");
    item("Loads", r.paths.length ? "when Claude touches " + r.paths.join(", ") : "every session, whole project");
    item("File", r.file ? code(r.file) : r.ended ? "removed (" + r.ended + ")" : "");
    if (r.match_pattern) {
      var w = el("span"); w.appendChild(code(r.match_pattern));
      w.appendChild(document.createTextNode(r.status === "block" ? " is denied" : " gets a reminder; each run counts as a break"));
      if (r.replace) { w.appendChild(document.createTextNode(". Instead: ")); w.appendChild(code(r.replace)); }
      item("Command check", w);
    }
    item("Times broken", r.violations ? String(r.violations) : "");
    item("Came up", !r.measurable ? "loads every session, so it can't be measured" :
         r.hits ? r.hits + " time(s), last " + r.last_hit.slice(0, 19).replace("T", " ") : "not yet");
    item("Quiet", r.idle ? "hasn't come up for a while; it may no longer matter (/nsit:forget " + r.id + ")" : "", "warn");
    item("Ends", r.expiry ? r.expiry + (r.expiry_met ? " (met: " + r.expiry_met + "; retired at the next session start)" : "") : "");
    item("Stale", r.stale.join("; "), "warn");
    if (r.events.length) {
      var ol = el("ol", "events");
      r.events.forEach(function (e) {
        var li = el("li"), k = el("span", "k"), t = el("span", "t");
        k.textContent = e.kind; t.textContent = " " + e.ts.slice(0, 19).replace("T", " ");
        li.appendChild(k); li.appendChild(t);
        if (e.reason) { li.appendChild(el("br")); li.appendChild(document.createTextNode(e.reason)); }
        ol.appendChild(li);
      });
      item("History", ol);
    }
    d.appendChild(dl);
  }

  if (data.notes.length) {
    var n = document.getElementById("notes");
    n.hidden = false;
    var h3 = el("h3"); h3.textContent = "Notes: instruction files and commands that keep failing"; n.appendChild(h3);
    var ul = el("ul");
    data.notes.forEach(function (x) { var li = el("li"); li.textContent = x.reason + " (" + x.ts.slice(0, 10) + ")"; ul.appendChild(li); });
    n.appendChild(ul);
  }
})();
</script>
</body>
</html>
"""
