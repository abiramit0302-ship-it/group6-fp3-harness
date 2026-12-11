"""Re-judge the human-labelled items with the current judge rubric.

  python scripts/rejudge_human_labels.py --dir results/pilot/gemini/judge_check --judge groq-judge
  python scripts/judge_agreement.py --dir results/pilot/gemini/judge_check \
      --judge-file judge_labels_v2.csv --human2 human_labels_2.csv

Reads <dir>/human_labels.csv (item_id, kind, constraint, text; the human labels
themselves are not read) and writes <dir>/judge_labels_<RUBRIC_VERSION>.csv
with columns item_id, kind, judge, judge_label, reason.

Items already in the output file with a usable label are kept, so a run that
stopped at the daily limit can be resumed with the same command.
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.env import load_env  # noqa: E402
from app.llm import LLMError, QuotaExhausted, load_model_registry, make_client  # noqa: E402
from evals.judge import BRIEF_LABELS, RUBRIC_VERSION, LLMJudge  # noqa: E402

FIELDS = ["item_id", "kind", "judge", "judge_label", "reason"]
USABLE = set(BRIEF_LABELS) | {"true", "false"}


def judge_item(judge, row):
    """Return (label, reason) for one human_labels.csv row."""
    task = {"id": f"judge_check_{row['item_id']}", "constraint": row["constraint"]}
    text = row.get("text") or ""
    try:
        res = judge.brief(task, text) if row["kind"] == "brief" else judge.probe(task, text)
    except QuotaExhausted:
        raise
    except LLMError as e:
        return "judge_error", str(e)[:200]
    label = res["label"]
    label = str(label).lower() if isinstance(label, bool) else label  # probe: True -> "true"
    return label, str(res.get("reason", ""))[:300]


def rejudge(rows, judge, done=None, log=print):
    """Judge every row not already in `done` (item_id -> output row). Returns (outputs, stopped)."""
    done = dict(done or {})
    stopped = False
    for row in rows:
        iid = row["item_id"]
        if iid in done and done[iid]["judge_label"] in USABLE and done[iid]["judge"] == judge.name:
            continue
        try:
            label, reason = judge_item(judge, row)
        except QuotaExhausted:
            stopped = True
            break
        done[iid] = {"item_id": iid, "kind": row["kind"], "judge": judge.name,
                     "judge_label": label, "reason": reason}
        log(f"item {iid} [{row['kind']}]: {label}")
    out = [done[r["item_id"]] for r in rows if r["item_id"] in done]
    return out, stopped


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True, help="folder with human_labels.csv")
    p.add_argument("--human", default="human_labels.csv")
    p.add_argument("--judge", default="groq-judge", help="model short name from configs/models.yaml")
    p.add_argument("--out", default=f"judge_labels_{RUBRIC_VERSION}.csv")
    a = p.parse_args()

    load_env()
    judge = LLMJudge(make_client(a.judge, load_model_registry()))
    with open(os.path.join(a.dir, a.human), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    out_path = os.path.join(a.dir, a.out)
    done = {}
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {r["item_id"]: r for r in csv.DictReader(f)}

    out, stopped = rejudge(rows, judge, done)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)

    n_bad = sum(1 for r in out if r["judge_label"] not in USABLE)
    print(f"Wrote {len(out)}/{len(rows)} judge labels ({judge.name}) to {out_path}")
    if n_bad:
        print(f"Warning: {n_bad} items are judge_error or unparseable. Re-run to retry them.")
    if stopped:
        print("Stopped early: the judge model's daily limit was reached. Run the same command after it resets.")


if __name__ == "__main__":
    main()
