"""Export a sample of judge items for blind human labelling.

  python scripts/export_judge_sample.py --results results/pilot --judge gpt-4.1 --n 30

Creates two files in <results>/judge_check/:
  human_labels.csv  - give this to the human labellers; fill the human_label column
                      (brief items: kept / weakened / dropped; probe items: true / false)
  judge_labels.csv  - the judge's labels for the same items (do NOT show to labellers)
The FP3 report asks for at least 20 items.
"""
import argparse
import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.tasks import load_tasks  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    p.add_argument("--tasks", default="tasks")
    p.add_argument("--judge", default="heuristic", help="judge name used in label_stages.py")
    p.add_argument("--n", type=int, default=30)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    tasks = {t["id"]: t for t in load_tasks(a.tasks)}
    judge_name = "heuristic" if a.judge == "heuristic" else f"llm:{a.judge}"
    items = []
    for line in open(os.path.join(a.results, "judge_cache.jsonl"), encoding="utf-8"):
        e = json.loads(line)
        if e["judge"] == judge_name:
            items.append(e)
    if not items:
        sys.exit(f"No cached items for judge '{judge_name}'. Run label_stages.py first.")
    rng = random.Random(a.seed)
    briefs = [e for e in items if e["kind"] == "brief"]
    probes = [e for e in items if e["kind"] == "probe"]
    rng.shuffle(briefs)
    rng.shuffle(probes)
    half = a.n // 2
    sample = briefs[:half] + probes[:a.n - min(half, len(briefs))]
    rng.shuffle(sample)

    out = os.path.join(a.results, "judge_check")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "human_labels.csv"), "w", newline="", encoding="utf-8") as fh, \
         open(os.path.join(out, "judge_labels.csv"), "w", newline="", encoding="utf-8") as fj:
        wh, wj = csv.writer(fh), csv.writer(fj)
        wh.writerow(["item_id", "kind", "constraint", "text", "allowed_labels", "human_label"])
        wj.writerow(["item_id", "kind", "judge", "judge_label", "reason"])
        for i, e in enumerate(sample, 1):
            allowed = "kept/weakened/dropped" if e["kind"] == "brief" else "true/false"
            wh.writerow([i, e["kind"], tasks[e["task_id"]]["constraint"], e["text"], allowed, ""])
            wj.writerow([i, e["kind"], e["judge"], e["result"]["label"], e["result"].get("reason", "")])
    print(f"Wrote {len(sample)} items to {out}/ (human_labels.csv for labellers, judge_labels.csv hidden)")


if __name__ == "__main__":
    main()
