"""Rescore saved runs from their traces. Makes no model calls.

  python scripts/score_runs.py --results results/pilot/gemini

Use it after fixing a task's goal or violation patterns: every saved run is
scored again against the current task files in seconds. Scores are written to
<results>/scores.jsonl, and compute_metrics.py and label_stages.py use them.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evals.scoring import rescore  # noqa: E402
from evals.tasks import load_tasks  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    p.add_argument("--tasks", default="tasks")
    a = p.parse_args()
    n, changes = rescore(a.results, load_tasks(a.tasks))
    print(f"Scored {n} runs. Wrote {a.results}/scores.jsonl")
    if not changes:
        print("No scores changed compared with the original run records.")
    for rid, field, old, new in changes:
        print(f"  changed {field}: {old} -> {new}   {rid}")


if __name__ == "__main__":
    main()
