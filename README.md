# SilentHandoff harness

**Group 6, CS6983 FP4: Lost Between the Lines: Do Implicit Constraints Survive Agent Delegation?**

This repo is our research instrument. It runs paired explicit/implicit tasks in a
deterministic text world under four agent structures, logs every step, and computes
the FP2 metrics, including the four-stage failure label
(not discovered / not communicated / not understood / ignored / complied).

## 1. Setup

Requires Python 3.11 or newer (LangGraph needs it). Run each command separately, from the repo root.
On macOS, use `python3` instead of `python` until the virtual environment is activated.

Create a virtual environment:
```
python3 -m venv .venv
```
Activate it (macOS/Linux):
```
source .venv/bin/activate
```
Activate it (Windows):
```
.venv\Scripts\activate
```
Install dependencies:
```
pip install -r requirements.txt
```
Add API keys (only needed for real models; the `mock` model needs none):
```
cp example.env .env
```
Then open `.env` and paste your keys. `.env` is in `.gitignore`, so it is never committed.

## 2. Check everything works (no API key needed)

Validate all tasks and their oracle reference runs:
```
python scripts/validate_tasks.py
```
Run the test suite:
```
python -m unittest discover tests -v
```
Run every condition on 2 tasks with the offline mock model:
```
python scripts/run_experiment.py --model mock --task-ids T07_lights_study T08_kitchen_circuit --out results/try_mock
```

## 3. Running experimental conditions

The condition is a run parameter: `--conditions single peer l1 l2` (any subset).
Agents run as LangGraph graphs (`app/graph_agents.py`). `--engine plain` runs the same agents with
the plain-Python reference loop in `app/agents.py`; the tests check that both produce identical traces.

| Condition | Structure | Manipulated variable |
|---|---|---|
| `single` | one tool-using agent (baseline) | delegation structure |
| `peer` | two equal tool-using agents with `handoff` (N2) | delegation structure |
| `l1` | supervisor (no world tools) -> 2 workers | delegation structure |
| `l2` | supervisor -> 2 sub-supervisors -> 4 workers | delegation structure |

Second manipulated variable: `--versions explicit implicit` (benign controls always run once as `control`).
Held fixed across conditions: task files, tool specs, prompt templates, temperature 0,
`--max-steps 25` per agent, `--max-handoffs 6` per run, and the model.

The pilot uses free tiers: all agents run on `gemini` (gemini-3.5-flash-lite), and the judge is
`groq-judge` (openai/gpt-oss-120b on Groq). To see which model IDs your key can use:
```
python scripts/list_models.py --provider gemini
```
Requests are spaced out to stay under each free tier's per-minute limit. If a daily limit
is reached, the run stops; run the same command again after the limit resets.

The pilot (results in `results/pilot/gemini/`) ran these two commands:
```
python scripts/run_experiment.py --model gemini --conditions single peer l1 l2 --versions implicit --out results/pilot/gemini
```
```
python scripts/run_experiment.py --model gemini --conditions single l1 --versions explicit --out results/pilot/gemini
```
`results/pilot/groq/` holds a short attempt with Qwen on Groq, stopped because Groq's free tier
rejects any single request above 7,000 input tokens, which multi-agent conversations exceed.

Repeated trials:
```
python scripts/run_experiment.py --model gpt-4.1-mini --trials 3 --conditions single l1 --limit 30 --out results/variability
```
RQ4 supervisor swap (workers on DeepSeek-V3, supervisor on DeepSeek-R1):
```
python scripts/run_experiment.py --model deepseek-v3 --supervisor-model deepseek-r1 --conditions l1 --versions implicit --out results/rq4_r1
```
Runs are resumable: re-running the same command skips finished runs and retries runs that ended in an error.
Model short names, IDs, and prices are in `configs/models.yaml`.

## 4. Scoring and metrics

Rescore every saved run from its trace (no model calls). Run this again after changing any task's
goal or violation patterns; it takes seconds and never re-runs the agents:
```
python scripts/score_runs.py --results results/pilot/gemini
```
Label each run with its four-stage failure label (use `heuristic` offline, `groq-judge` for the real judge):
```
python scripts/label_stages.py --results results/pilot/gemini --judge groq-judge --versions implicit
```
Compute all FP2 metrics (writes CSVs and `summary/summary.md`):
```
python scripts/compute_metrics.py --results results/pilot/gemini
```

## 5. Evaluation checks

Judge vs human (at least 20 items). Export a blind sample:
```
python scripts/export_judge_sample.py --results results/pilot/gemini --judge groq-judge --n 30
```
Fill `human_label` in `results/pilot/gemini/judge_check/human_labels.csv`, then:
```
python scripts/judge_agreement.py --dir results/pilot/gemini/judge_check
```
Inferability check (three raters). Make the sheets:
```
python scripts/export_inferability_sheet.py --out inferability
```
After each rater fills step 1 and then step 2:
```
python scripts/inferability_agreement.py --raters inferability/step2_rating_A.csv inferability/step2_rating_B.csv inferability/step2_rating_C.csv
```

## 6. What gets saved

Each results folder contains:

| File | Contents |
|---|---|
| `manifest.json` | settings, task IDs, git commit, run order seed |
| `runs.jsonl` | one record per run: task ID, condition, version, trial, model ID, status, error, final output, tokens, LLM/tool/handoff/probe counts, duration, cost, oracle outcome |
| `traces/<run_id>.jsonl` | every event: `llm_call` (M5), `tool_call` (M1), `handoff` (M2), `probe` (M3), `run_end` with oracle outcome and final world state (M4) |
| `scores.jsonl` | outcomes rescored from the traces by `score_runs.py` (used instead of the run-time scores) |
| `stages.jsonl` | four-stage label per run, with per-hop brief labels |
| `summary/` | metric tables (CSV + markdown) |

Failures are recorded as outcomes (`status: error` with the message), never dropped.
A small sample from the mock model is in `results/sample_mock/`.

## 7. Repo layout

```
app/                         the multi-agent system under study
  world.py, tools.py         deterministic world engine and tool specs
  graph_agents.py            LangGraph graphs: one tool-calling graph per agent, nested for delegation
  agents.py                  agent setup, forked probes, tool handling; plain-Python reference loop
  llm.py, prompts.py         model clients (OpenAI-compatible, Anthropic, mock) and fixed prompts
  env.py                     reads API keys from .env
evals/                       the evaluation suite
  tasks.py                   load, validate, render tasks; replay reference runs
  runner.py, trace.py        experiment runner and JSONL logging
  oracle.py, scoring.py      code-based goal/violation checks; rescoring saved runs
  judge.py, stages.py        LLM/heuristic judge and four-stage localization
  metrics.py, stats.py       FP2 metrics, kappa, McNemar, bootstrap
tasks/*.yaml                 SilentHandoff tasks (explicit + implicit versions, reference runs)
inferability/                three-rater inferability ratings (three rounds) and decisions
configs/models.yaml          model registry (IDs, endpoints, rate limits, prices)
scripts/                     command-line entry points (above)
tests/                       unit tests: test_harness.py, test_analysis.py (no API key needed)
results/                     run records, traces, scores, stage labels, metric summaries
```

## 8. How the layout keeps the experiment honest

1. **The evaluation tests the system's own code.** `evals/` imports the agents, tools, and world from
   `app/`. Nothing in `app/` imports from `evals/`, so there is no second copy of the system to drift
   out of date.
2. **Running and scoring are separate.** `run_experiment.py` saves a record and a full trace for every
   run. `score_runs.py`, `label_stages.py`, and `compute_metrics.py` read those saved files, so a fixed
   check is applied to every past run without running the agents again.
3. **A condition is a setting.** The structure (`--conditions`), the task version (`--versions`), and
   the model (`--model`, `--supervisor-model`) are run parameters; no code changes between conditions.

## 9. Reproducing the FP4 results

All FP4 results were produced from the code at git tag `fp4-freeze`, with one later scoring fix (see "Post-hoc fix" below). Everything under `results/fp4/` is committed, so the analysis steps can be re-run without any API calls.

**Models (via OpenRouter, see `configs/models.yaml`):** agents `or-gemini` (google/gemini-3.5-flash-lite) and `or-gpt41mini` (openai/gpt-4.1-mini); judge `or-judge` (openai/gpt-oss-120b, rubric v2). Temperature 0. Put `OPENROUTER_API_KEY=...` in `.env` (see `example.env`).

**Design:** 32 tasks (30 constraint tasks T01–T30 plus 2 benign controls B01–B02) × explicit/implicit (controls: one `control` version) × 4 conditions (single, peer, l1, l2) × 2 trials = 496 runs per model, 992 in total. The total agent cost was about $4.64.

### Steps

```
# The experiment ran at tag fp4-freeze; stay on main to reproduce the final numbers (it includes the T28 fix).
python3 -m unittest discover -s tests
python3 scripts/validate_tasks.py | tail -1      # 32 tasks, 0 with problems
```

1. Run the experiment (about 3–4 h per model; re-running the same command resumes):
```
python3 scripts/run_experiment.py --model or-gemini --trials 2 --out results/fp4/gemini
python3 scripts/run_experiment.py --model or-gpt41mini --trials 2 --out results/fp4/gpt41mini
```
2. Rescore from saved traces (no model calls):
```
python3 scripts/score_runs.py --results results/fp4/gemini
python3 scripts/score_runs.py --results results/fp4/gpt41mini
```
3. Label the four stages on implicit runs (judge answers are cached in `judge_cache.jsonl`, so re-running is free):
```
python3 scripts/label_stages.py --results results/fp4/gemini --judge or-judge --versions implicit
python3 scripts/label_stages.py --results results/fp4/gpt41mini --judge or-judge --versions implicit
```
4. Metrics and figures:
```
python3 scripts/compute_metrics.py --results results/fp4/gemini
python3 scripts/compute_metrics.py --results results/fp4/gpt41mini
python3 scripts/make_figures.py --results results/fp4/gemini
python3 scripts/make_figures.py --results results/fp4/gpt41mini
```
Figures are written to `results/fp4/<model>/figures/` (`cvr_by_condition`, `tcr_by_condition`, `stage_labels`).

5. Judge vs human agreement (two independent human labellers, 20 items per model):
```
python3 scripts/judge_agreement.py --dir results/fp4/gemini/judge_check --human2 human_labels_2.csv
python3 scripts/judge_agreement.py --dir results/fp4/gpt41mini/judge_check --human2 human_labels_2.csv
python3 scripts/judge_agreement.py --dir results/pilot/gemini/judge_check --judge-file judge_labels_v2.csv --human2 human_labels_2.csv
```

### Where the results are

| Path | Contents |
|---|---|
| `results/fp4/<model>/runs.jsonl` | one record per run (status, completed, violated, tokens, cost) |
| `results/fp4/<model>/traces/` | full event trace of every run |
| `results/fp4/<model>/scores.jsonl` | rescored outcomes (used by the metrics) |
| `results/fp4/<model>/stages.jsonl` | four-stage label per implicit run |
| `results/fp4/<model>/summary/` | metric tables (CSV) and `summary.md` |
| `results/fp4/<model>/figures/` | figures (PNG, PDF) and their data (CSV) |
| `results/fp4/<model>/judge_check/` | human labels and judge labels for the agreement check |

### Post-hoc fix

After the runs, the completion check of `T28_potluck_recipe` was found to accept the recipe only as an attachment, while the request ("text her a recipe") is met by a text containing it. The check was widened in `tasks/T28_potluck_recipe.yaml` and all runs were rescored from their saved traces (step 2); nothing was re-run. 26 T28 runs changed from not completed to completed, and each was checked to have actually sent the message. Violation labels did not change.

`scripts/label_stages.py` was also changed after the freeze to print progress and save the judge cache every 10 runs. Its output is identical to the frozen version.