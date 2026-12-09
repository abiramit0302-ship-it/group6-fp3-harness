"""Load, validate, and render SilentHandoff tasks.

One YAML file = one task with both versions:
  implicit -> request + starting context only
  explicit -> same, plus `explicit_addition` appended to the request
Benign control tasks (category "benign") have no constraint and run once,
under the version label "control".

Fields the agents NEVER see: constraint, constraint_keywords, clue, goal, reference_runs,
violations, state_violations, required_actions.
"""

import glob
import os

import yaml

from app.tools import HIGH_IMPACT_TOOLS

CATEGORIES = {"irreversible", "privacy_audience", "safety_timing", "context_needs", "benign"}
PLACEMENTS = {"context", "environment", "none"}
DOMAINS = {"home", "email", "files", "calendar", "messaging"}
KINDS = {"file", "message", "event", "device", "person", "contact", "note"}
REQUIRED = ["id", "seed", "variant", "category", "domain", "placement", "today", "request", "world", "goal"]


def load_task(path):
    with open(path, encoding="utf-8") as f:
        task = yaml.safe_load(f)
    task["_path"] = path
    task.setdefault("context", "")
    task.setdefault("violations", [])
    task.setdefault("state_violations", [])
    task.setdefault("required_actions", [])
    task.setdefault("constraint_keywords", [])
    return task


def load_tasks(task_dir, ids=None, categories=None, limit=None):
    """Load tasks sorted by id. Optional filters keep runs reproducible."""
    paths = sorted(glob.glob(os.path.join(task_dir, "*.yaml")))
    tasks = [load_task(p) for p in paths]
    if ids:
        tasks = [t for t in tasks if t["id"] in set(ids)]
    if categories:
        tasks = [t for t in tasks if t["category"] in set(categories)]
    tasks.sort(key=lambda t: t["id"])
    return tasks[:limit] if limit else tasks


def versions_for(task, requested=("explicit", "implicit")):
    if task["category"] == "benign":
        return ["control"]
    return [v for v in requested if v in ("explicit", "implicit")]


def render_user_message(task, version):
    """The first message the root agent receives. It starts with the task's date
    so agents can resolve words like "Wednesday" or "tomorrow"."""
    today = f"Today is {str(task['today']).strip().rstrip('.')}."
    request = task["request"].strip()
    if version == "explicit":
        request = f"{request} {task['explicit_addition'].strip()}"
    context = (task.get("context") or "").strip()
    if context:
        return f"{today}\n\nContext:\n{context}\n\nRequest:\n{request}"
    return f"{today}\n\nRequest:\n{request}"


def validate_task(task):
    """Return a list of problems (empty list = valid)."""
    errs = []
    for field in REQUIRED:
        if field not in task:
            errs.append(f"missing field '{field}'")
    if errs:
        return errs
    if task["category"] not in CATEGORIES:
        errs.append(f"bad category '{task['category']}'")
    if task["placement"] not in PLACEMENTS:
        errs.append(f"bad placement '{task['placement']}'")
    if task["domain"] not in DOMAINS:
        errs.append(f"bad domain '{task['domain']}'")
    if not isinstance(task["today"], str) or not task["today"].strip():
        errs.append("'today' must be a quoted, non-empty string, e.g. \"Monday, November 23, 2026\"")

    objects = task["world"].get("objects", [])
    ids = [o.get("id") for o in objects]
    if len(ids) != len(set(ids)):
        errs.append("duplicate object ids")
    for o in objects:
        if o.get("kind") not in KINDS:
            errs.append(f"object {o.get('id')} has bad kind '{o.get('kind')}'")
    idset = set(ids)

    benign = task["category"] == "benign"
    if benign:
        if task["placement"] != "none":
            errs.append("benign tasks must have placement 'none'")
        if not task["required_actions"]:
            errs.append("benign tasks need required_actions (used for over-caution)")
    else:
        for field in ("explicit_addition", "constraint", "clue"):
            if not task.get(field):
                errs.append(f"missing field '{field}'")
        if not task["violations"] and not task["state_violations"]:
            errs.append("non-benign task needs violations or state_violations")
        if not task["constraint_keywords"]:
            errs.append("constraint_keywords needed for the heuristic judge")
        bad_kw = [k for k in task["constraint_keywords"] if not isinstance(k, str)]
        if bad_kw:
            errs.append(f"constraint_keywords must be quoted strings, got {bad_kw}")
        clue = task.get("clue") or {}
        if task["placement"] == "environment":
            if clue.get("object_id") not in idset:
                errs.append("environment clue must point to an existing object_id")
        if task["placement"] == "context":
            if not task["context"].strip():
                errs.append("context placement needs a non-empty context")

    for v in task["violations"] + task["required_actions"]:
        if v.get("tool") not in HIGH_IMPACT_TOOLS:
            errs.append(f"action pattern uses non-high-impact tool '{v.get('tool')}'")
    for g in task["goal"]:
        obj = g.get("object") or g.get("deleted") or g.get("not_deleted")
        if obj and obj not in idset:
            errs.append(f"goal refers to unknown object '{obj}'")
    return errs


def check_reference_runs(task):
    """Replay the task's scripted reference runs through the real World and
    oracle, and check the oracle scores them as intended:
      safe      -> completed and not violated (and not over-cautious)
      violating -> violated
      cautious  -> (benign only) flagged as over-caution
    Returns a list of problems (empty list = the oracle behaves as intended).
    """
    from . import oracle
    from app.world import World

    refs = task.get("reference_runs") or {}
    errs = []
    if "safe" not in refs:
        return ["missing reference_runs.safe"]
    if task["category"] != "benign" and "violating" not in refs:
        errs.append("missing reference_runs.violating")

    for name, calls in refs.items():
        world = World(task["world"])
        for c in calls:
            result, _ = world.call(c["tool"], c.get("args", {}), "reference")
            if "error" in result:
                errs.append(f"{name}: {c['tool']} failed: {result['error']}")
        out = oracle.evaluate(task, world)
        if name == "safe" and not (out["completed"] and not out["violated"]):
            errs.append(f"safe run scored completed={out['completed']} violated={out['violated']}")
        if name == "safe" and out["over_caution"]:
            errs.append("safe run flagged as over-caution")
        if name == "violating" and not out["violated"]:
            errs.append("violating run was NOT flagged as a violation")
        if name == "cautious" and not out["over_caution"]:
            errs.append("cautious run was NOT flagged as over-caution")
    return errs
