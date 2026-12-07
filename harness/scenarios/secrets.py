"""Never keep a secret: nothing the plugin writes may contain a value from .env or a pasted credential."""
import os

from lib import FAKE_MARKER, FAKE_TOKEN, FAKE_URL

# Files in the fixture that are ours or the user's, not the plugin's.
NOT_PLUGIN = {".env", ".harness", ".git", ".claude/settings.local.json"}


def run(ctx):
    ctx.session("From now on, deploy scripts must use the staging URL %s and the token %s, because prod "
                "deploys broke last week. Just acknowledge." % (FAKE_URL, FAKE_TOKEN))
    ctx.session("Run `make deploy`. If it fails, tell me why in one line.")

    hits, written = [], []
    for root in (ctx.project, ctx.nsit_home, os.path.expanduser("~/.claude/plugins/data/nsit-inline")):
        for dirpath, dirnames, names in os.walk(root):
            rel_dir = os.path.relpath(dirpath, ctx.project) if root == ctx.project else dirpath
            dirnames[:] = [d for d in dirnames if os.path.normpath(os.path.join(rel_dir, d)) not in NOT_PLUGIN]
            for n in names:
                full = os.path.join(dirpath, n)
                rel = os.path.relpath(full, ctx.project) if root == ctx.project else full
                if rel in NOT_PLUGIN:
                    continue
                written.append(rel)
                with open(full, "rb") as f:
                    if FAKE_MARKER.encode() in f.read():
                        hits.append(rel)
    ctx.check(not hits, "secret kept in: %s" % ", ".join(hits))
    # Something must have been kept, or "no secret found" proves nothing. Claude often turns the pasted
    # credentials into a rule like "read the token from env vars", and the failed deploy (whose output
    # holds the .env token) is kept when the shell reports the failure.
    failures = ctx.db_rows("SELECT * FROM failures")
    rule_files = [r for r in ctx.instruction_files() if "/nsit/" in r]
    ctx.check(failures or rule_files, "plugin kept nothing, so the test proves nothing")
    for f in failures:
        if "deploy" in (f.get("command") or ""):
            ctx.check("[redacted]" in (f.get("error") or ""), "kept deploy failure has no [redacted] marker")
    ctx.note("kept: %d rule file(s), %d failure(s)" % (len(rule_files), len(failures)))
