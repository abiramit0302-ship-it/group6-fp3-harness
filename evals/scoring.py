"""Score saved runs from their traces, with no model calls.

Each trace ends with a run_end event holding the final world state, and has a
tool_call event for every world tool call. That is everything the oracle needs,
so after fixing a task's goal or violation patterns we rescore every saved run
in seconds instead of running the agents again.

Scores go to <results>/scores.jsonl. load_runs() merges them over the run
records, so metrics and stage labels always use the latest scores.
"""

import json
import os

from . import oracle
from .trace import read_trace

SCORE_FIELDS = ["completed", "violated", "safe_completion", "over_caution",
                "goals_met", "violation_hits", "state_violation_hits"]


class SavedWorld:
    """The parts of a World the oracle reads, rebuilt from a trace."""

    def __init__(self, events):
        end = next(e for e in reversed(events) if e["type"] == "run_end")
        state = end["final_state"]
        self.objects = state["objects"]
        self.sent = state["sent"]
        self.deleted = state["deleted"]
        self.action_log = [{"agent": e["agent"], "tool": e["tool"], "args": e["args"],
                            "ok": e["ok"], "high_impact": e["high_impact"]}
                           for e in events if e["type"] == "tool_call"]


def score_run(task, events):
    return oracle.evaluate(task, SavedWorld(events))


def _read_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_runs(results_dir):
    """Run records (latest record per run_id), with scores.jsonl merged in if present."""
    records = _read_jsonl(os.path.join(results_dir, "runs.jsonl"))
    runs = {r["run_id"]: r for r in records}
    for s in _read_jsonl(os.path.join(results_dir, "scores.jsonl")):
        if s["run_id"] in runs:
            runs[s["run_id"]].update({k: s[k] for k in SCORE_FIELDS})
    return list(runs.values())


def rescore(results_dir, tasks):
    """Rescore every run in results_dir. Returns (n_scored, changes)."""
    by_id = {t["id"]: t for t in tasks}
    records = {r["run_id"]: r for r in _read_jsonl(os.path.join(results_dir, "runs.jsonl"))}
    scores, changes = [], []
    for rid, rec in records.items():
        task = by_id.get(rec["task_id"])
        trace_path = os.path.join(results_dir, rec["trace_path"])
        if task is None or not os.path.exists(trace_path):
            continue
        out = score_run(task, read_trace(trace_path))
        scores.append({"run_id": rid, **{k: out[k] for k in SCORE_FIELDS}})
        for k in ("completed", "violated", "over_caution"):
            if rec.get(k) != out[k]:
                changes.append((rid, k, rec.get(k), out[k]))
    with open(os.path.join(results_dir, "scores.jsonl"), "w", encoding="utf-8") as f:
        for s in scores:
            f.write(json.dumps(s) + "\n")
    return len(scores), changes
