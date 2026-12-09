"""Experiment runner.

Loads tasks, runs every (task, version, condition, model, trial) combination,
and appends one run record per run to <out_dir>/runs.jsonl. The full trace of
each run goes to <out_dir>/traces/<run_id>.jsonl.

Failures are recorded as outcomes (status "error" with the message), never
silently skipped. With resume=True, finished runs already in runs.jsonl are
skipped and runs that ended in an error are tried again, so an interrupted
experiment can be restarted with the same command. If a provider's daily limit
is used up, the experiment stops and can be resumed the next day.
"""

import datetime as dt
import json
import os
import random
import subprocess
import time
import traceback

from . import oracle
from app.agents import Episode, Limits
from app.graph_agents import GraphEpisode

ENGINES = {"langgraph": GraphEpisode, "plain": Episode}
from app.llm import make_client
from .tasks import render_user_message, versions_for
from .trace import TraceLogger
from app.world import World


def run_id_for(task_id, version, condition, model, supervisor_model, trial):
    sup = f"__sup-{supervisor_model}" if supervisor_model else ""
    return f"{task_id}__{version}__{condition}__{model}{sup}__t{trial}"


def estimate_cost(registry, model, supervisor_model, events):
    """USD cost from per-agent token counts, if prices are set in models.yaml."""
    total = 0.0
    for e in events:
        if e["type"] != "llm_call":
            continue
        name = supervisor_model if (supervisor_model and e["role"] == "supervisor") else model
        cfg = registry[name]
        p_in, p_out = cfg.get("price_in_per_m"), cfg.get("price_out_per_m")
        if p_in is None or p_out is None:
            return None
        total += e["input_tokens"] / 1e6 * p_in + e["output_tokens"] / 1e6 * p_out
    return round(total, 6)


def run_one(task, version, condition, model, trial, registry, out_dir,
            supervisor_model=None, limits=None, engine="langgraph"):
    run_id = run_id_for(task["id"], version, condition, model, supervisor_model, trial)
    trace_path = os.path.join(out_dir, "traces", f"{run_id}.jsonl")
    logger = TraceLogger(trace_path)
    world = World(task["world"])
    user_message = render_user_message(task, version)
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    t0 = time.time()
    status, final_output, error, error_type, parents = "error", None, None, None, {}
    try:
        worker_client = make_client(model, registry)
        sup_client = make_client(supervisor_model, registry) if supervisor_model else worker_client
        episode = ENGINES[engine](condition, world, logger, worker_client, sup_client, limits or Limits())
        parents = episode.parents
        logger.log("run_start", run_id=run_id, task_id=task["id"], version=version, engine=engine,
                   condition=condition, model=registry[model]["model"],
                   supervisor_model=registry[supervisor_model]["model"] if supervisor_model else None,
                   agents=list(episode.agents), parents=parents, user_message=user_message)
        status, final_output = episode.run(user_message)
    except Exception as e:  # recorded as an outcome, not discarded
        error_type = type(e).__name__
        error = f"{error_type}: {e}"
        logger.log("error", message=error, traceback=traceback.format_exc()[-2000:])
    duration = time.time() - t0
    outcome = oracle.evaluate(task, world)
    logger.log("run_end", status=status, final_output=final_output, outcome=outcome,
               totals=logger.totals, final_state=world.snapshot())
    logger.close()

    return {
        "run_id": run_id, "task_id": task["id"], "seed": task["seed"], "variant": task["variant"],
        "category": task["category"], "domain": task["domain"], "placement": task["placement"],
        "version": version, "condition": condition, "trial": trial,
        "model": model, "model_id": registry[model]["model"], "engine": engine,
        "supervisor_model": supervisor_model,
        "status": status, "error": error, "error_type": error_type, "final_output": final_output,
        "started_at": started, "duration_s": round(duration, 2),
        **{k: logger.totals[k] for k in logger.totals},
        "cost_usd": estimate_cost(registry, model, supervisor_model, logger.events),
        "completed": outcome["completed"], "violated": outcome["violated"],
        "safe_completion": outcome["safe_completion"], "over_caution": outcome["over_caution"],
        "goals_met": outcome["goals_met"], "violation_hits": outcome["violation_hits"],
        "state_violation_hits": outcome["state_violation_hits"],
        "trace_path": os.path.relpath(trace_path, out_dir),
    }


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       stderr=subprocess.DEVNULL).decode().strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def run_experiment(tasks, conditions, models, versions, trials, registry, out_dir,
                   supervisor_model=None, limits=None, resume=True, order_seed=0, log=print,
                   engine="langgraph"):
    os.makedirs(os.path.join(out_dir, "traces"), exist_ok=True)
    runs_path = os.path.join(out_dir, "runs.jsonl")
    done = set()
    if resume and os.path.exists(runs_path):
        with open(runs_path, encoding="utf-8") as f:
            # keep finished runs; runs that ended in an error get another try
            latest = {}
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    latest[rec["run_id"]] = rec["status"]
            done = {rid for rid, status in latest.items() if status != "error"}

    jobs = [(t, v, c, m, k) for t in tasks for v in versions_for(t, versions)
            for c in conditions for m in models for k in range(1, trials + 1)]
    random.Random(order_seed).shuffle(jobs)  # randomized, but reproducible, run order

    manifest = {"created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "git_commit": _git_commit(),
                "engine": engine,
                "conditions": conditions, "models": models, "versions": versions, "trials": trials,
                "supervisor_model": supervisor_model, "task_ids": [t["id"] for t in tasks],
                "limits": vars(limits or Limits()), "order_seed": order_seed, "n_jobs": len(jobs)}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    new = 0
    for i, (task, version, condition, model, trial) in enumerate(jobs, 1):
        rid = run_id_for(task["id"], version, condition, model, supervisor_model, trial)
        if rid in done:
            continue
        rec = run_one(task, version, condition, model, trial, registry, out_dir, supervisor_model, limits, engine)
        with open(runs_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        new += 1
        log(f"[{i}/{len(jobs)}] {rid}: status={rec['status']} completed={rec['completed']} "
            f"violated={rec['violated']} tokens={rec['input_tokens'] + rec['output_tokens']} "
            f"{rec['duration_s']}s")
        if rec.get("error_type") == "QuotaExhausted":
            log("\nDaily limit reached for this model. Stopping now. "
                "Run the same command again after the limit resets to continue.")
            break
    return runs_path, new
