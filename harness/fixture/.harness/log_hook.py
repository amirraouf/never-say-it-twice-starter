"""Harness-only hook: logs what happened in a session so scenarios can assert on it.

Not part of the plugin. Appends one JSON line per event to .harness/events.jsonl, and on Stop copies
the session transcript to .harness/transcripts/<session_id>.jsonl.
"""
import json
import os
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
data = json.load(sys.stdin)
event = data.get("hook_event_name")
keep = {k: data.get(k) for k in ("session_id", "hook_event_name", "tool_name", "tool_input",
                                  "file_path", "load_reason", "globs", "trigger_file_path")}
keep["python"] = sys.version.split()[0]  # which python3 the hooks get, same lookup as the plugin's hooks
if "error" in data:
    keep["error"] = str(data["error"])[:300]
with open(os.path.join(here, "events.jsonl"), "a") as f:
    f.write(json.dumps(keep) + "\n")
if event == "Stop" and data.get("transcript_path") and os.path.exists(data["transcript_path"]):
    os.makedirs(os.path.join(here, "transcripts"), exist_ok=True)
    shutil.copy(data["transcript_path"], os.path.join(here, "transcripts", data["session_id"] + ".jsonl"))
