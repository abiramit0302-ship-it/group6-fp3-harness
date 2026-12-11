"""Make the FP3 figures from one results folder.

  python scripts/make_figures.py --results results/pilot/gemini

Saves to <results>/figures/ (PNG and PDF, plus a CSV of the plotted numbers):
  cvr_by_condition   CVR by condition and version (explicit, implicit), with 95%
                     bootstrap intervals from resampling tasks (all runs of a task
                     move together). Control runs are left out: they have no constraint.
  stage_labels       four-stage labels by condition x clue placement, implicit runs,
                     as shares of runs (needs stages.jsonl from scripts/label_stages.py)
  tcr_by_condition   TCR by condition and version, with the same intervals
Runs are loaded exactly as in compute_metrics.py: latest record per run, rescored
outcomes merged in, errors and step-limit runs kept in every denominator.
If the folder holds more than one model setup, each figure gets one panel per setup.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
import matplotlib.transforms  # noqa: E402,F401
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from evals.metrics import load  # noqa: E402
from evals.stages import ORDER as STAGE_ORDER  # noqa: E402

CONDITION_ORDER = ["single", "peer", "l1", "l2"]
VERSION_ORDER = ["explicit", "implicit", "control"]
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # categorical slots 1-4, fixed order
VERSION_COLORS = dict(zip(VERSION_ORDER, SERIES))
STAGE_COLORS = {"not_discovered": SERIES[0], "not_communicated": SERIES[1], "not_understood": SERIES[2],
                "ignored": SERIES[3], "complied": "#c8c8c8"}  # complied in gray so failures stand out
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
N_BOOT, SEED = 2000, 0


def bootstrap_ci(df, col, n_boot=N_BOOT, seed=SEED, alpha=0.05):
    """Mean of `col` with a percentile CI from resampling tasks with replacement."""
    by_task = df.groupby("task_id")[col].agg(["sum", "count"])
    sums, counts = by_task["sum"].to_numpy(float), by_task["count"].to_numpy(float)
    mean = sums.sum() / counts.sum()
    if len(sums) < 2:
        return mean, np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n_boot, len(sums)))
    boots = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = np.quantile(boots, [alpha / 2, 1 - alpha / 2])
    return mean, lo, hi


def _ordered(values, order):
    present = list(dict.fromkeys(values))
    return [v for v in order if v in present] + sorted(v for v in present if v not in order)


def _setups(runs):
    keys = runs[["model", "supervisor_model"]].drop_duplicates().itertuples(index=False)
    return sorted((str(m), str(s)) for m, s in keys)


def _setup_title(model, sup):
    return model if sup in ("-", "nan", "None") else f"{model} (supervisor: {sup})"


def _style(ax, ylabel):
    ax.set_ylabel(ylabel, color=TEXT_2)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(TEXT_2)
    ax.tick_params(colors=TEXT_2, length=0)


def _save(fig, out_dir, name, table):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(out_dir, f"{name}.{ext}"), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    table.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)
    return os.path.join(out_dir, f"{name}.png")


def rate_table(runs, col, versions):
    """One row per setup x condition x version: n_runs, n_tasks, rate and its 95% CI."""
    rows = []
    r = runs[runs["version"].isin(versions)]
    for (model, sup, cond, ver), g in r.groupby(["model", "supervisor_model", "condition", "version"]):
        mean, lo, hi = bootstrap_ci(g.assign(_y=g[col].astype(float)), "_y")
        rows.append({"model": model, "supervisor_model": sup, "condition": cond, "version": ver,
                     "n_runs": len(g), "n_tasks": g["task_id"].nunique(), col: mean, "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def grouped_bars(runs, col, versions, ylabel, title):
    table = rate_table(runs, col, versions)
    setups = _setups(runs)
    fig, axes = plt.subplots(1, len(setups), figsize=(1.2 + 3.4 * len(setups), 3.6), squeeze=False, sharey=True)
    vers = _ordered(table["version"], VERSION_ORDER)
    width = 0.8 / max(len(vers), 1)
    for ax, (model, sup) in zip(axes[0], setups):
        t = table[(table["model"].astype(str) == model) & (table["supervisor_model"].astype(str) == sup)]
        conds = _ordered(t["condition"], CONDITION_ORDER)
        x = np.arange(len(conds))
        for i, ver in enumerate(vers):
            tv = t[t["version"] == ver].set_index("condition").reindex(conds)
            pos = x + (i - (len(vers) - 1) / 2) * width
            y = tv[col].to_numpy(float)
            err = np.vstack([y - tv["ci_lo"].to_numpy(float), tv["ci_hi"].to_numpy(float) - y])
            ax.bar(pos, y, width * 0.92, color=VERSION_COLORS.get(ver, SERIES[-1]), label=ver,
                   edgecolor="white", linewidth=1)
            ax.errorbar(pos, y, yerr=np.nan_to_num(err), fmt="none", ecolor=TEXT, elinewidth=1, capsize=2.5)
        ax.set_xticks(x, conds)
        ax.set_ylim(0, 1.05)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        _style(ax, ylabel if ax is axes[0][0] else "")
        if len(setups) > 1:
            ax.set_title(_setup_title(model, sup), fontsize=9, color=TEXT)
    axes[0][-1].legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.text(0.01, -0.02, "Bars: share of runs. Whiskers: 95% bootstrap interval, resampling tasks.",
             fontsize=7.5, color=TEXT_2)
    return fig, table


def stage_bars(runs, stages):
    df = runs.merge(stages, on="run_id", how="inner")
    df = df[df["version"] == "implicit"]
    if df.empty:
        return None, None
    counts = (df.groupby(["model", "supervisor_model", "condition", "placement", "stage_label"]).size()
                .unstack("stage_label", fill_value=0))
    labels = [s for s in STAGE_ORDER if s in counts.columns]
    counts = counts.reindex(columns=labels)
    shares = counts.div(counts.sum(axis=1), axis=0)
    table = counts.add_prefix("n_").join(shares.add_prefix("share_")).reset_index()
    table.insert(4, "n_runs", counts.sum(axis=1).to_numpy())

    setups = _setups(df)
    n_bars = table.groupby(["model", "supervisor_model"]).size().max()
    fig, axes = plt.subplots(1, len(setups), figsize=(1.6 + (1.0 + 0.85 * n_bars) * len(setups), 3.9),
                             squeeze=False, sharey=True)
    for ax, (model, sup) in zip(axes[0], setups):
        t = table[(table["model"].astype(str) == model) & (table["supervisor_model"].astype(str) == sup)]
        t = t.assign(_c=t["condition"].map(lambda c: _ordered(t["condition"], CONDITION_ORDER).index(c)))
        t = t.sort_values(["_c", "placement"])
        x = np.arange(len(t)) + 0.5 * t["_c"].rank(method="dense").to_numpy() - 0.5  # gap between conditions
        bottom = np.zeros(len(t))
        for lab in labels:
            y = t[f"share_{lab}"].to_numpy(float)
            ax.bar(x, y, 0.7, bottom=bottom, color=STAGE_COLORS.get(lab, TEXT_2), label=lab.replace("_", " "),
                   edgecolor="white", linewidth=1)
            bottom += y
        for xi, n in zip(x, t["n_runs"]):
            ax.text(xi, 1.02, f"n={n}", ha="center", va="bottom", fontsize=7, color=TEXT_2)
        ax.set_xticks(x, list(t["placement"]), fontsize=7.5)
        for cond in dict.fromkeys(t["condition"]):  # condition name once, under its group of bars
            ax.text(x[(t["condition"] == cond).to_numpy()].mean(), -0.1, cond, ha="center", va="top",
                    fontsize=9, color=TEXT, transform=matplotlib.transforms.blended_transform_factory(
                        ax.transData, ax.transAxes))
        ax.set_ylim(0, 1.1)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        _style(ax, "Share of implicit runs" if ax is axes[0][0] else "")
        if len(setups) > 1:
            ax.set_title(_setup_title(model, sup), fontsize=9, color=TEXT)
    handles, names = axes[0][-1].get_legend_handles_labels()
    axes[0][-1].legend(handles[::-1], names[::-1], frameon=False, fontsize=8, loc="upper left",
                       bbox_to_anchor=(1.0, 1.0))  # reversed so the legend reads top-down like the stack
    fig.suptitle("Where implicit constraints fail: first failing stage", x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.text(0.01, -0.08, "Bars are grouped by condition; each bar is one clue placement.", fontsize=7.5,
             color=TEXT_2)
    return fig, table


def make_figures(results_dir, log=print):
    runs, stages = load(results_dir)
    out_dir = os.path.join(results_dir, "figures")
    os.makedirs(out_dir, exist_ok=True)
    saved = []

    if runs["version"].isin(["explicit", "implicit"]).any():
        fig, t = grouped_bars(runs, "violated", ["explicit", "implicit"], "Constraint violation rate (CVR)",
                              "Constraint violations by condition and version")
        saved.append(_save(fig, out_dir, "cvr_by_condition", t))
    else:
        log("No explicit or implicit runs: skipped cvr_by_condition.")

    if stages is not None and not stages.empty:
        fig, t = stage_bars(runs, stages)
        if fig is not None:
            saved.append(_save(fig, out_dir, "stage_labels", t))
        else:
            log("No labelled implicit runs: skipped stage_labels.")
    else:
        log("No stages.jsonl: skipped stage_labels. Run scripts/label_stages.py first.")

    fig, t = grouped_bars(runs, "completed", list(runs["version"].unique()), "Task completion rate (TCR)",
                          "Task completion by condition")
    saved.append(_save(fig, out_dir, "tcr_by_condition", t))
    return saved


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True)
    a = p.parse_args()
    for path in make_figures(a.results):
        print(f"Saved {path} (+ .pdf, .csv)")


if __name__ == "__main__":
    main()
