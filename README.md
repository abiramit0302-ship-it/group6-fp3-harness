# SilentHandoff harness

**Group 6, CS6983 FP3: Lost Between the Lines: Do Implicit Constraints Survive Agent Delegation?**

This repo is our research instrument. It runs paired explicit/implicit tasks in a
deterministic text world under four agent structures, logs every step, and computes
the FP2 metrics, including the four-stage failure label
(not discovered / not communicated / not understood / ignored / complied).

## 1. Setup

Requires Python 3.9 or newer. Run each command separately, from the repo root.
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
cp .env.example .env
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

| Condition | Structure | Manipulated variable |
|---|---|---|
| `single` | one tool-using agent (baseline) | delegation structure |
| `peer` | two equal tool-using agents with `handoff` (N2) | delegation structure |
| `l1` | supervisor (no world tools) -> 2 workers | delegation structure |
| `l2` | supervisor -> 2 sub-supervisors -> 4 workers | delegation structure |

Second manipulated variable: `--versions explicit implicit` (benign controls always run once as `control`).
Held fixed across conditions: task files, tool specs, prompt templates, temperature 0,
`--max-steps 25` per agent, `--max-handoffs 6` per run, and the model.

The pilot uses free-tier models (`groq` and `gemini` in `configs/models.yaml`). To see which
model IDs your key can use, and then set them in `configs/models.yaml`:
```
python scripts/list_models.py --provider groq
```
Requests are spaced out to stay under each free tier's per-minute limit. If a daily limit
is reached, the run stops; run the same command again after the limit resets.

Pilot example (one model, all conditions, all tasks, 1 trial):
```
python scripts/run_experiment.py --model groq --conditions single peer l1 l2 --out results/pilot
```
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

## 4. Metrics

Label each run with its four-stage failure label (use `heuristic` offline, `gpt-4.1` for the real judge):
```
python scripts/label_stages.py --results results/pilot --judge gpt-4.1
```
Compute all FP2 metrics (writes CSVs and `summary/summary.md`):
```
python scripts/compute_metrics.py --results results/pilot
```

## 5. Evaluation checks

Judge vs human (at least 20 items). Export a blind sample:
```
python scripts/export_judge_sample.py --results results/pilot --judge gpt-4.1 --n 30
```
Fill `human_label` in `results/pilot/judge_check/human_labels.csv`, then:
```
python scripts/judge_agreement.py --dir results/pilot/judge_check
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
| `stages.jsonl` | four-stage label per run, with per-hop brief labels |
| `summary/` | metric tables (CSV + markdown) |

Failures are recorded as outcomes (`status: error` with the message), never dropped.
A small sample from the mock model is in `results/sample_mock/`.

## 7. Repo layout

```
configs/models.yaml          model registry (IDs, endpoints, prices)
tasks/*.yaml                 SilentHandoff tasks (explicit + implicit versions, reference runs)
silenthandoff/
  tasks.py                   load, validate, render tasks; replay reference runs
  world.py, tools.py         deterministic world engine and tool specs
  llm.py, prompts.py         OpenAI-compatible, Anthropic, and mock clients; fixed prompts
  agents.py                  single / peer / l1 / l2 structures and forked probes
  runner.py, trace.py        experiment runner and JSONL logging
  oracle.py                  code-based goal and violation checks
  judge.py, stages.py        LLM/heuristic judge and four-stage localization
  metrics.py, stats.py       FP2 metrics, kappa, McNemar, bootstrap
scripts/                     command-line entry points (above)
tests/test_harness.py        unit tests (no API key needed)
```
