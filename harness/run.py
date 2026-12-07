"""Run the nsit eval scenarios and print PASS/FAIL per scenario and run.

Usage: harness/run.sh [scenario ...] [--times N] [--jobs J] [--model M] [-v]
With no scenario names, runs them all. Output for each run goes to harness/out/<stamp>/<scenario>-<n>/.
"""
import argparse
import concurrent.futures
import datetime
import importlib
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

SCENARIO_DIR = os.path.join(lib.HARNESS, "scenarios")


def all_scenarios():
    return sorted(f[:-3] for f in os.listdir(SCENARIO_DIR) if f.endswith(".py") and not f.startswith("_"))


def run_one(name, n, out_root, args):
    """Run scenario `name` once. Returns (name, n, passed, failures, notes, out_dir)."""
    out_dir = os.path.join(out_root, "%s-%d" % (name, n))
    os.makedirs(out_dir)
    # The project lives in the system temp folder, so no CLAUDE.md above it (this repo, ~) loads.
    work = tempfile.mkdtemp(prefix="nsit-%s-" % name)
    ctx = lib.Ctx(name, work, model=args.model, verbose=args.verbose)
    try:
        ctx.make_fixture()
        importlib.import_module("scenarios." + name).run(ctx)
    except lib.SetupError as e:
        ctx.fail("setup: %s" % e)
    except Exception:
        ctx.fail("crashed:\n" + traceback.format_exc())
    # Keep the session logs and the project next to the results; the temp folder stays for poking at.
    for f in os.listdir(work):
        if f.startswith("session-"):
            os.replace(os.path.join(work, f), os.path.join(out_dir, f))
    with open(os.path.join(out_dir, "result.txt"), "w") as f:
        f.write("project: %s\n" % ctx.project)
        f.write("\n".join(["FAIL: " + m for m in ctx.failures] + ["note: " + m for m in ctx.notes]) + "\n")
    return name, n, not ctx.failures, ctx.failures, ctx.notes, out_dir


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("scenarios", nargs="*")
    p.add_argument("--times", type=int, default=1)
    p.add_argument("--jobs", type=int, default=4, help="scenario runs in parallel")
    p.add_argument("--model")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()

    names = list(dict.fromkeys(args.scenarios)) or all_scenarios()  # a name given twice runs once
    unknown = set(names) - set(all_scenarios())
    if unknown:
        p.error("unknown scenario(s): %s (have: %s)" % (", ".join(sorted(unknown)), ", ".join(all_scenarios())))

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_root = os.path.join(lib.HARNESS, "out", stamp)
    os.makedirs(out_root)
    print("nsit harness: %s x%d -> %s" % (", ".join(names), args.times, os.path.relpath(out_root, lib.REPO)))

    jobs = [(name, n) for name in names for n in range(1, args.times + 1)]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run_one, name, n, out_root, args) for name, n in jobs]
        for fut in concurrent.futures.as_completed(futures):
            name, n, ok, failures, notes, _ = fut.result()
            results.append((name, n, ok))
            print("%s  %s run %d" % ("PASS" if ok else "FAIL", name, n))
            for m in failures:
                print("        " + m.replace("\n", "\n        "))
            for m in notes:
                print("        note: " + m)

    print("\nSummary")
    failed = 0
    for name in names:
        runs = [ok for nm, _, ok in results if nm == name]
        passed = sum(runs)
        failed += len(runs) - passed
        print("  %-14s %d/%d" % (name, passed, len(runs)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
