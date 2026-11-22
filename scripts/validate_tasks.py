"""Check every task file.

1. Schema: required fields, valid categories, goal/violation objects exist.
2. Oracle check: replays each task's scripted reference runs (safe, violating,
   cautious) and confirms the oracle scores them as intended.

Run this after adding or editing a task:
  python scripts/validate_tasks.py
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.tasks import check_reference_runs, load_tasks, validate_task  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tasks", default="tasks")
    a = p.parse_args()
    tasks = load_tasks(a.tasks)
    n_bad = 0
    for t in tasks:
        errs = validate_task(t)
        if not errs:
            errs = check_reference_runs(t)
        status = "OK " if not errs else "BAD"
        n_bad += bool(errs)
        print(f"{status} {t['id']}" + ("" if not errs else "\n     - " + "\n     - ".join(errs)))

    cells = collections.Counter((t["category"], t["placement"]) for t in tasks)
    print("\nCoverage (category x placement):")
    for (cat, pl), n in sorted(cells.items()):
        print(f"  {cat:18s} {pl:12s} {n}")
    print("Domains:", dict(collections.Counter(t["domain"] for t in tasks)))
    print(f"\n{len(tasks)} tasks, {n_bad} with problems.")
    sys.exit(1 if n_bad else 0)


if __name__ == "__main__":
    main()
