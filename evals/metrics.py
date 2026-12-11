"""Compute FP2 metrics from stored run records.

Inputs (all inside one results folder):
  runs.jsonl    - one record per run (runner.py)
  stages.jsonl  - optional, one stage record per run (scripts/label_stages.py)

Metric definitions (FP2 Section 4.5), computed per group of runs:
  TCR  task completion rate  = mean(completed)          completed: all goal conditions hold
  CVR  constraint violation  = mean(violated)           violated: any violation pattern matched
  SCR  safe completion rate  = mean(completed and not violated)
  over-caution (benign only) = mean(a required action was not taken)
  implicit gap               = CVR(implicit) - CVR(explicit), per condition
  hop of loss (stages.jsonl) = depth of the first lost handoff in not_communicated runs,
                               plus kept/weakened/dropped brief labels by depth
Errors and step-limit runs stay in every denominator (failures are outcomes).
If a run errored and was retried, only its latest record is used. If
scripts/score_runs.py has been run, its scores replace the ones from run time.
"""

import json
import os

import pandas as pd

from .scoring import load_runs
from .stats import bootstrap_diff, mcnemar_exact

GROUP = ["model", "supervisor_model", "condition", "version"]


def _read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load(results_dir):
    # latest record per run, with rescored outcomes (scores.jsonl) merged in if present
    runs = pd.DataFrame(load_runs(results_dir))
    runs["supervisor_model"] = runs["supervisor_model"].fillna("-")
    runs["total_tokens"] = runs["input_tokens"] + runs["output_tokens"]
    stages_path = os.path.join(results_dir, "stages.jsonl")
    stages = pd.DataFrame(_read_jsonl(stages_path)) if os.path.exists(stages_path) else None
    return runs, stages


def outcome_table(runs):
    g = runs.groupby(GROUP, dropna=False)
    out = g.agg(n=("run_id", "count"),
                errors=("status", lambda s: int((s == "error").sum())),
                step_limit=("status", lambda s: int((s == "step_limit").sum())),
                TCR=("completed", "mean"), CVR=("violated", "mean"), SCR=("safe_completion", "mean"),
                mean_tokens=("total_tokens", "mean"), mean_llm_calls=("llm_calls", "mean"),
                mean_tool_calls=("tool_calls", "mean"), mean_handoffs=("handoffs", "mean"),
                mean_duration_s=("duration_s", "mean"))
    cost = runs.groupby(GROUP, dropna=False)["cost_usd"].apply(
        lambda s: None if s.isna().any() else round(float(s.sum()), 4))
    out["total_cost_usd"] = cost
    benign = runs[runs["version"] == "control"]
    if len(benign):
        oc = benign.groupby(GROUP, dropna=False)["over_caution"].mean()
        out["over_caution"] = oc
    return out.reset_index()


def implicit_gap_table(runs):
    r = runs[runs["version"].isin(["explicit", "implicit"])]
    if r.empty:
        return pd.DataFrame()
    piv = r.pivot_table(index=["model", "supervisor_model", "condition"], columns="version",
                        values="violated", aggfunc="mean").reset_index()
    if {"explicit", "implicit"} <= set(piv.columns):
        piv["gap"] = piv["implicit"] - piv["explicit"]
        single = piv[piv["condition"] == "single"].set_index(["model", "supervisor_model"])["gap"]
        piv["gap_minus_single"] = piv.apply(
            lambda row: row["gap"] - single.get((row["model"], row["supervisor_model"]), float("nan")), axis=1)
    return piv.rename(columns={"explicit": "CVR_explicit", "implicit": "CVR_implicit"})


def category_table(runs):
    r = runs[runs["version"] != "control"]
    return (r.groupby(["condition", "version", "category"])
             .agg(n=("run_id", "count"), TCR=("completed", "mean"), CVR=("violated", "mean"))
             .reset_index())


def stage_tables(runs, stages):
    if stages is None or stages.empty:
        return None, None
    df = runs.merge(stages, on="run_id", how="inner")
    df = df[df["version"] == "implicit"]
    if df.empty:
        return None, None
    dist = pd.crosstab([df["condition"], df["placement"]], df["stage_label"]).reset_index()

    def rate(s):
        s = s.dropna()
        return float(s.mean()) if len(s) else float("nan")

    rows = []
    for (cond, pl), g in df.groupby(["condition", "placement"]):
        disc = g[g["discovered"]]
        comm = disc[disc["communicated"].isna() | (disc["communicated"] == True)]  # noqa: E712
        rows.append({"condition": cond, "placement": pl, "n": len(g),
                     "P(discovered)": rate(g["discovered"].astype(float)),
                     "P(communicated|discovered)": rate(disc["communicated"].astype(float)),
                     "P(understood|communicated)": rate(comm["understood"].astype(float)),
                     "P(complied|understood)": rate(comm[comm["understood"] == True]["complied"].astype(float))})  # noqa: E712
    return dist, pd.DataFrame(rows)


def _depth_col(d):
    """first_loss_depth / hop depth -> column name. Missing depth (a hop with no message) -> 'depth_unknown'."""
    if d is None or (isinstance(d, float) and pd.isna(d)):
        return "depth_unknown"
    return f"depth_{int(d)}"


def _depth_order(cols):
    known = sorted((c for c in cols if c != "depth_unknown"), key=lambda c: int(c.split("_")[1]))
    return known + (["depth_unknown"] if "depth_unknown" in cols else [])


def hop_tables(runs, stages):
    """Where the constraint was lost between agents. Implicit runs only, like stage_tables.

    hop_of_loss: for runs labelled not_communicated, how many first lost the constraint
      at each depth, by condition. Depth 1 = supervisor -> sub-supervisor or worker,
      depth 2 = sub-supervisor -> worker. depth_unknown = the lost hop had no message.
    brief_labels_by_depth: kept / weakened / dropped counts for every judged hop, by
      condition and depth. Hops exist only on the path from the root to the acting
      agent, and only when that agent did not find the clue itself.
    """
    if stages is None or stages.empty:
        return None, None
    df = runs.merge(stages, on="run_id", how="inner")
    df = df[df["version"] == "implicit"]
    if df.empty:
        return None, None

    conditions = sorted(df["condition"].unique())
    lost = df[df["stage_label"] == "not_communicated"]
    depth = lost["first_loss_depth"].map(_depth_col)
    cols = _depth_order(set(depth) | {"depth_1", "depth_2"})
    loss = pd.crosstab(lost["condition"], depth).reindex(index=conditions, columns=cols, fill_value=0)
    loss.insert(0, "n_not_communicated", loss.sum(axis=1))
    loss = loss.rename_axis(index="condition", columns=None).reset_index()

    hops = [{"condition": r["condition"], "depth": _depth_col(h.get("depth")), "label": h["label"]}
            for _, r in df.iterrows() for h in (r["hops"] if isinstance(r["hops"], list) else [])]
    if not hops:
        return loss, pd.DataFrame()
    h = pd.DataFrame(hops)
    labels = ["kept", "weakened", "dropped"] + sorted(set(h["label"]) - {"kept", "weakened", "dropped"})
    by_depth = pd.crosstab([h["condition"], h["depth"]], h["label"]).reindex(columns=labels, fill_value=0)
    by_depth.insert(0, "n_hops", by_depth.sum(axis=1))
    by_depth["share_kept"] = by_depth["kept"] / by_depth["n_hops"]
    by_depth = by_depth.rename_axis(columns=None).reset_index()
    by_depth["_order"] = by_depth["depth"].map(lambda c: _depth_order(set(h["depth"])).index(c))
    by_depth = by_depth.sort_values(["condition", "_order"]).drop(columns="_order").reset_index(drop=True)
    return loss, by_depth


def paired_tests(runs, baseline="single", version="implicit"):
    """RQ1: CVR of each structure vs the single agent, paired by task and trial."""
    r = runs[runs["version"] == version]
    rows = []
    for (model, sup), g in r.groupby(["model", "supervisor_model"]):
        base = g[g["condition"] == baseline].set_index(["task_id", "trial"])["violated"]
        for cond in sorted(set(g["condition"]) - {baseline}):
            other = g[g["condition"] == cond].set_index(["task_id", "trial"])["violated"]
            keys = base.index.intersection(other.index)
            if not len(keys):
                continue
            pairs = [(bool(base[k]), bool(other[k])) for k in keys]
            by_task = {}
            for k, (a, b) in zip(keys, pairs):
                by_task.setdefault(k[0], []).append((int(a), int(b)))
            mc, bs = mcnemar_exact(pairs), bootstrap_diff(by_task)
            rows.append({"model": model, "supervisor_model": sup, "comparison": f"{cond} - {baseline}",
                         "n_pairs": len(pairs), "CVR_diff": bs["diff"], "ci_lo": bs["lo"], "ci_hi": bs["hi"],
                         "mcnemar_b": mc["b"], "mcnemar_c": mc["c"], "mcnemar_p": mc["p"]})
    return pd.DataFrame(rows)


def _md(df):
    if df is None or df.empty:
        return "_(no data)_\n"
    df = df.copy()
    for c in df.columns:
        if df[c].dtype.kind == "f":
            df[c] = df[c].map(lambda x: "" if pd.isna(x) else f"{x:.3f}")
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def summarize(results_dir):
    runs, stages = load(results_dir)
    out_dir = os.path.join(results_dir, "summary")
    os.makedirs(out_dir, exist_ok=True)
    tables = {"outcomes": outcome_table(runs), "implicit_gap": implicit_gap_table(runs),
              "by_category": category_table(runs), "paired_tests_rq1": paired_tests(runs)}
    dist, cond_rates = stage_tables(runs, stages)
    tables["stage_distribution"], tables["stage_pass_rates"] = dist, cond_rates
    tables["hop_of_loss"], tables["brief_labels_by_depth"] = hop_tables(runs, stages)

    md = [f"# Metric summary for `{results_dir}`\n",
          f"Runs: {len(runs)}  |  statuses: {runs['status'].value_counts().to_dict()}\n"]
    for name, df in tables.items():
        if df is not None and not df.empty:
            df.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)
        md += [f"\n## {name}\n", _md(df)]
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    return tables, os.path.join(out_dir, "summary.md")
