"""Run experimental conditions on tasks and save run records.

Examples:
  python scripts/run_experiment.py --model mock --conditions single l1 --limit 3 --out results/smoke
  python scripts/run_experiment.py --model gpt-4.1-mini --conditions single peer l1 l2 --out results/pilot
  python scripts/run_experiment.py --model deepseek-v3 --supervisor-model deepseek-r1 \
      --conditions l1 --versions implicit --out results/rq4_r1
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.agents import CONDITIONS, Limits  # noqa: E402
from app.env import load_env  # noqa: E402
from app.llm import LLMError, load_model_registry, make_client  # noqa: E402
from evals.runner import run_experiment  # noqa: E402
from evals.tasks import load_tasks, validate_task  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tasks", default="tasks", help="folder of task YAML files")
    p.add_argument("--task-ids", nargs="*", help="only these task ids")
    p.add_argument("--categories", nargs="*", help="only these categories")
    p.add_argument("--limit", type=int, help="first N tasks (sorted by id)")
    p.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=CONDITIONS)
    p.add_argument("--versions", nargs="+", default=["explicit", "implicit"], choices=["explicit", "implicit"])
    p.add_argument("--model", nargs="+", required=True, help="short name(s) from configs/models.yaml")
    p.add_argument("--supervisor-model", help="RQ4: different model for supervisor roles only")
    p.add_argument("--trials", type=int, default=1, help="repetitions per task/condition")
    p.add_argument("--max-steps", type=int, default=25)
    p.add_argument("--max-handoffs", type=int, default=6)
    p.add_argument("--order-seed", type=int, default=0)
    p.add_argument("--no-resume", action="store_true", help="re-run even if run_id exists")
    p.add_argument("--engine", default="langgraph", choices=["langgraph", "plain"],
                   help="agent loop engine: LangGraph graphs (default) or the plain-Python reference loop")
    p.add_argument("--models-config", default="configs/models.yaml")
    p.add_argument("--out", required=True, help="output folder, e.g. results/pilot")
    a = p.parse_args()

    load_env()
    registry = load_model_registry(a.models_config)
    tasks = load_tasks(a.tasks, a.task_ids, a.categories, a.limit)
    bad = {t["id"]: validate_task(t) for t in tasks if validate_task(t)}
    if bad:
        sys.exit(f"Invalid tasks, run scripts/validate_tasks.py: {bad}")
    if not tasks:
        sys.exit("No tasks selected.")
    for name in a.model + ([a.supervisor_model] if a.supervisor_model else []):
        try:  # fail fast on a missing key or unknown model, before any run starts
            make_client(name, registry)
        except (LLMError, KeyError) as e:
            sys.exit(f"Cannot use model '{name}': {e}")

    runs_path, n = run_experiment(tasks, a.conditions, a.model, a.versions, a.trials, registry, a.out,
                                  supervisor_model=a.supervisor_model,
                                  limits=Limits(a.max_steps, a.max_handoffs),
                                  resume=not a.no_resume, order_seed=a.order_seed,
                                  engine=a.engine)
    print(f"\nDone: {n} new runs appended to {runs_path}")
    print(f"Next: python scripts/compute_metrics.py --results {a.out}")


if __name__ == "__main__":
    main()
