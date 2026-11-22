"""Compute FP2 metrics from saved run records.

  python scripts/compute_metrics.py --results results/pilot

Writes CSV tables and summary.md to <results>/summary/ and prints the summary.
Run scripts/label_stages.py first if you want the four-stage tables.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from silenthandoff.metrics import summarize  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    a = p.parse_args()
    _, md_path = summarize(a.results)
    print(open(md_path, encoding="utf-8").read())
    print(f"\nSaved tables to {os.path.dirname(md_path)}/")


if __name__ == "__main__":
    main()
