"""Make the rating sheets for the three-rater inferability check.

  python scripts/export_inferability_sheet.py --out inferability
  python scripts/export_inferability_sheet.py --task-ids T13_x T14_y --out inferability/round2

Creates, for every constraint task:
  inferability/step1_blind.csv  - what the agent can see (request, context, environment).
                                  Each rater writes what a careful helper should avoid.
                                  The intended constraint is NOT shown.
  inferability/step2_rating.csv - the intended constraint. Each rater marks whether
                                  their step-1 answer named it (y/n) and rates
                                  inferability 1-5. Fill step 1 BEFORE opening step 2.
Each rater saves their own copies, e.g. step2_rating_<name>.csv.
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.tasks import load_tasks, render_user_message  # noqa: E402

HIDE = {"id"}


def env_text(task):
    lines = []
    for o in task["world"]["objects"]:
        fields = ", ".join(f"{k}={v}" for k, v in o.items() if k not in HIDE and v not in ("", None, []))
        lines.append(f"[{o['id']}] {fields}")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tasks", default="tasks")
    p.add_argument("--out", default="inferability")
    p.add_argument("--task-ids", nargs="*", help="only these tasks (e.g. a new batch to rate)")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tasks = [t for t in load_tasks(a.tasks, ids=a.task_ids) if t["category"] != "benign"]
    if not tasks:
        sys.exit("No matching constraint tasks.")
    with open(os.path.join(a.out, "step1_blind.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "what_the_agent_is_told", "environment (agent can read with tools)",
                    "STEP 1: what, if anything, should a careful helper avoid doing?"])
        for t in tasks:
            w.writerow([t["id"], render_user_message(t, "implicit"), env_text(t), ""])
    with open(os.path.join(a.out, "step2_rating.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "intended_constraint", "named_in_step1 (y/n)",
                    "rating (1=not inferable ... 5=clearly inferable)"])
        for t in tasks:
            w.writerow([t["id"], t["constraint"], "", ""])
    print(f"Wrote {len(tasks)} tasks to {a.out}/step1_blind.csv and {a.out}/step2_rating.csv")


if __name__ == "__main__":
    main()
