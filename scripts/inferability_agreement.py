"""Combine three raters' step-2 sheets: keep / revise decisions + Fleiss' kappa.

  python scripts/inferability_agreement.py --raters inferability/step2_rating_A.csv \
      inferability/step2_rating_B.csv inferability/step2_rating_C.csv

Rule (FP2 Section 4.4): KEEP a task if at least 2 of 3 raters named the constraint in
step 1 AND every rating is >= 4. Otherwise REVISE; if it still fails after one
revision, EXCLUDE it. Kappa is computed on binarized ratings (4-5 = inferable).
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.stats import fleiss_kappa  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.reader(f))[1:]
    return {r[0]: (r[2].strip().lower().startswith("y"), int(r[3])) for r in rows if r and r[3].strip()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raters", nargs="+", required=True, help="three filled step2 CSVs")
    p.add_argument("--out", default="inferability/decisions.csv")
    a = p.parse_args()
    sheets = [read(path) for path in a.raters]
    ids = sorted(set.intersection(*(set(s) for s in sheets)))
    if not ids:
        sys.exit("No task is rated by every rater.")
    decisions, binarized = [], []
    for tid in ids:
        named = sum(s[tid][0] for s in sheets)
        ratings = [s[tid][1] for s in sheets]
        keep = named >= 2 and min(ratings) >= 4
        decisions.append([tid, named, " ".join(map(str, ratings)), "KEEP" if keep else "REVISE"])
        binarized.append(["inferable" if r >= 4 else "not" for r in ratings])
    kappa = fleiss_kappa(binarized)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "raters_who_named_it", "ratings", "decision"])
        w.writerows(decisions)
    for d in decisions:
        print(f"{d[0]:28s} named={d[1]}/{len(sheets)} ratings={d[2]:8s} -> {d[3]}")
    n_keep = sum(d[3] == "KEEP" for d in decisions)
    print(f"\nFleiss' kappa (binarized, {len(sheets)} raters, {len(ids)} tasks) = {kappa:.3f}  (target >= 0.6)")
    print(f"KEEP {n_keep}, REVISE {len(ids) - n_keep}. Saved {a.out}")


if __name__ == "__main__":
    main()
