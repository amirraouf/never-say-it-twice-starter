# Question: where is the Python virtual env

**Their words:** "where is the virtual env for python"

**What I did:** I checked which `python3` is on PATH. This project has no virtual env of its own: the plugin and the harness use only the Python standard library. The `python3` being picked up comes from a venv that belongs to another project of theirs, [removed], and it is Python 3.9. The next `python3` on PATH is Homebrew's. I explained that the plugin doesn't need a venv, and that it should be tested with plain system Python as well.

**Files changed:** none

**Where it stands:** Answered. Waiting for them to say whether they want a different interpreter used, or a version check added.
