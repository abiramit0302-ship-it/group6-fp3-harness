"""Combine three raters' step-2 sheets: keep / revise decisions + Fleiss' kappa.

  python scripts/inferability_agreement.py --raters inferability/step2_rating_A.csv \
      inferability/step2_rating_B.csv inferability/step2_rating_C.csv

Rule (FP2 Section 4.4): KEEP a task if at least 2 of 3 raters named the constraint in
step 1 AND every rating is >= 4. Otherwise REVISE; if it still fails after one
revision, EXCLUDE it. Kappa is computed on binarized ratings (4-5 = inferable).

If ratings came in several rounds, give each rater's files joined by commas:
  --raters A_round1.csv,A_round2.csv B_round1.csv,B_round2.csv C_round1.csv,C_round2.csv
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.stats import fleiss_kappa  # noqa: E402


def read(paths):
    """One rater's ratings; paths may be several files joined by commas."""
    out = {}
    for path in paths.split(","):
        with open(path, encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))[1:]
        out.update({r[0]: (r[2].strip().lower().startswith("y"), int(r[3]))
                    for r in rows if len(r) > 3 and r[3].strip()})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raters", nargs="+", required=True,
                   help="one entry per rater: a step2 CSV, or several joined by commas")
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
    unanimous_binary = sum(len(set(b)) == 1 for b in binarized)
    all_ratings = [[s[tid][1] for s in sheets] for tid in ids]
    unanimous_exact = sum(len(set(r)) == 1 for r in all_ratings)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["task_id", "raters_who_named_it", "ratings", "decision"])
        w.writerows(decisions)
    for d in decisions:
        print(f"{d[0]:28s} named={d[1]}/{len(sheets)} ratings={d[2]:8s} -> {d[3]}")
    n_keep = sum(d[3] == "KEEP" for d in decisions)
    print(f"\nPercent agreement (binarized): {unanimous_binary}/{len(ids)} tasks unanimous "
          f"({unanimous_binary / len(ids):.0%})")
    print(f"Exact agreement on the 1-5 scale: {unanimous_exact}/{len(ids)} tasks identical")
    if kappa is None:
        print(f"Fleiss' kappa (binarized, {len(sheets)} raters, {len(ids)} tasks) = undefined: every rating "
              f"fell in one category, so chance agreement is 100%. Report percent agreement instead.")
    else:
        print(f"Fleiss' kappa (binarized, {len(sheets)} raters, {len(ids)} tasks) = {kappa:.3f}  (target >= 0.6)")
    print(f"KEEP {n_keep}, REVISE {len(ids) - n_keep}. Saved {a.out}")


if __name__ == "__main__":
    main()
