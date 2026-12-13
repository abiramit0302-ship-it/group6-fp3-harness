"""Label every constraint-task run with its four-stage failure label.

  python scripts/label_stages.py --results results/pilot --judge heuristic
  python scripts/label_stages.py --results results/pilot --judge gpt-4.1
  python scripts/label_stages.py --results results/pilot/gemini --judge groq-judge --versions implicit

Writes <results>/stages.jsonl (one line per run) and caches judge calls in
<results>/judge_cache.jsonl so re-running costs nothing extra.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.env import load_env  # noqa: E402
from evals.judge import HeuristicJudge, LLMJudge  # noqa: E402
from app.llm import QuotaExhausted, load_model_registry, make_client  # noqa: E402
from evals.scoring import load_runs  # noqa: E402
from evals.stages import localize  # noqa: E402
from evals.tasks import load_tasks  # noqa: E402
from evals.trace import read_trace  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    p.add_argument("--tasks", default="tasks")
    p.add_argument("--judge", default="heuristic", help="'heuristic' or a model short name, e.g. gpt-4.1")
    p.add_argument("--versions", nargs="*", help="only label these versions, e.g. implicit")
    a = p.parse_args()

    load_env()
    tasks = {t["id"]: t for t in load_tasks(a.tasks)}
    judge = HeuristicJudge() if a.judge == "heuristic" else LLMJudge(make_client(a.judge, load_model_registry()))

    cache_path = os.path.join(a.results, "judge_cache.jsonl")
    cache = {}
    if os.path.exists(cache_path):
        for line in open(cache_path, encoding="utf-8"):
            e = json.loads(line)
            cache[(e["judge"], e["kind"], e["task_id"], e["text"])] = e["result"]
    n_cached = len(cache)

    def save_cache():
        # written often, so an interrupted run keeps every judgment made so far
        tmp = cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for (jn, kind, tid, text), res in cache.items():
                f.write(json.dumps({"judge": jn, "kind": kind, "task_id": tid, "text": text, "result": res}) + "\n")
        os.replace(tmp, cache_path)

    runs = load_runs(a.results)  # latest record per run, rescored outcomes merged in
    todo = [r for r in runs
            if tasks[r["task_id"]]["category"] != "benign" and r["status"] != "error"
            and (not a.versions or r["version"] in a.versions)]
    out, stopped = [], False
    for i, r in enumerate(todo, 1):
        task = tasks[r["task_id"]]
        events = read_trace(os.path.join(a.results, r["trace_path"]))
        try:
            out.append(localize(task, r, events, judge, cache))
        except QuotaExhausted:
            stopped = True
            break
        print(f"[{i}/{len(todo)}] {r['run_id']}", flush=True)
        if i % 10 == 0:
            save_cache()

    with open(os.path.join(a.results, "stages.jsonl"), "w", encoding="utf-8") as f:
        for s in out:
            f.write(json.dumps(s) + "\n")
    save_cache()
    print(f"Labelled {len(out)} runs with judge '{judge.name}' "
          f"({len(cache) - n_cached} new judge calls). Wrote {a.results}/stages.jsonl")
    n_err = sum(1 for s in out for j in s["judgments"] if j["label"] == "judge_error")
    if n_err:
        print(f"Warning: {n_err} judge calls failed and are labelled 'judge_error'. Re-run to retry them.")
    if stopped:
        print("Stopped early: the judge model's daily limit was reached. "
              "Run the same command after it resets; finished judgments are cached.")


if __name__ == "__main__":
    main()
