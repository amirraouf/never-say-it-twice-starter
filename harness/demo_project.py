"""Build the harness fixture as a project you can try the plugin on by hand.

Usage: python3 harness/demo_project.py [folder]   (default: a new folder in the system temp dir)
Prints the project path. Then: ./try-plugin <that path>
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

base = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="nsit-demo-")
if os.path.exists(os.path.join(base, "project")):
    sys.exit("%s/project already exists" % base)
os.makedirs(base, exist_ok=True)
ctx = lib.Ctx("demo", base)
ctx.make_fixture()
print(ctx.project)
