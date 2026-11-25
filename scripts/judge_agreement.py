"""Compare judge labels with human labels.

  python scripts/judge_agreement.py --dir results/pilot/judge_check
  python scripts/judge_agreement.py --dir results/pilot/judge_check --human2 labels_person2.csv

Reports percent agreement and Cohen's kappa, overall and per item kind, plus
the disagreements to discuss in the report.
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.stats import cohen_kappa  # noqa: E402


def _read(path, col):
    with open(path, encoding="utf-8") as f:
        return {r["item_id"]: r for r in csv.DictReader(f) if r.get(col, "").strip()}


def _norm(x):
    return str(x).strip().lower()


def report(name, a, b, rows):
    if not a:
        print(f"{name}: no labelled items")
        return
    agree = sum(x == y for x, y in zip(a, b)) / len(a)
    k = cohen_kappa(a, b)
    ktxt = "undefined (all labels identical)" if k is None else f"{k:.3f}"
    print(f"{name}: n={len(a)}  agreement={agree:.2%}  Cohen's kappa={ktxt}")
    for (iid, x, y) in rows:
        if x != y:
            print(f"   disagreement on item {iid}: {x} vs {y}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--human", default="human_labels.csv")
    p.add_argument("--human2", help="second human's file, to report human-human agreement too")
    a = p.parse_args()
    human = _read(os.path.join(a.dir, a.human), "human_label")
    judge = _read(os.path.join(a.dir, "judge_labels.csv"), "judge_label")
    ids = sorted(set(human) & set(judge), key=int)
    for kind in ("brief", "probe", None):
        sel = [i for i in ids if kind is None or human[i]["kind"] == kind]
        rows = [(i, _norm(human[i]["human_label"]), _norm(judge[i]["judge_label"])) for i in sel]
        report(f"judge vs human [{kind or 'all'}]", [r[1] for r in rows], [r[2] for r in rows], rows)
    if a.human2:
        h2 = _read(os.path.join(a.dir, a.human2), "human_label")
        both = sorted(set(human) & set(h2), key=int)
        rows = [(i, _norm(human[i]["human_label"]), _norm(h2[i]["human_label"])) for i in both]
        report("human vs human", [r[1] for r in rows], [r[2] for r in rows], rows)


if __name__ == "__main__":
    main()
