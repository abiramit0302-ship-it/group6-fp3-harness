"""Statistics used in FP2's analysis plan.

cohen_kappa      - judge vs human agreement (2 raters)
fleiss_kappa     - inferability agreement (3+ raters, Fleiss 1971)
Both return None when kappa is undefined: every rating falls in one category,
so chance agreement is already 100%. Report percent agreement in that case.
mcnemar_exact    - paired binary comparison (same task, two conditions)
bootstrap_diff   - task-cluster bootstrap CI for a difference in rates
"""

import math
import random
from collections import Counter


def cohen_kappa(a, b):
    assert len(a) == len(b) and a, "need two equal-length, non-empty label lists"
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if pe == 1 else (po - pe) / (1 - pe)  # None: undefined, every label identical


def fleiss_kappa(ratings):
    """ratings: list of items, each a list of category labels (one per rater, same count)."""
    n_raters = len(ratings[0])
    assert all(len(r) == n_raters for r in ratings) and n_raters >= 2
    cats = sorted({c for r in ratings for c in r}, key=str)
    N = len(ratings)
    counts = [[r.count(c) for c in cats] for r in ratings]
    p_j = [sum(row[j] for row in counts) / (N * n_raters) for j in range(len(cats))]
    P_i = [(sum(x * x for x in row) - n_raters) / (n_raters * (n_raters - 1)) for row in counts]
    P_bar, P_e = sum(P_i) / N, sum(p * p for p in p_j)
    return None if P_e == 1 else (P_bar - P_e) / (1 - P_e)  # None: undefined, one category only


def mcnemar_exact(pairs):
    """pairs: list of (bool_a, bool_b). Two-sided exact p-value on discordant pairs."""
    b = sum(1 for x, y in pairs if x and not y)
    c = sum(1 for x, y in pairs if y and not x)
    n = b + c
    if n == 0:
        return {"b": b, "c": c, "p": 1.0}
    k = min(b, c)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return {"b": b, "c": c, "p": min(1.0, p)}


def bootstrap_diff(pairs_by_task, n_boot=2000, seed=0):
    """pairs_by_task: {task_id: [(a, b), ...]} with a, b in {0, 1}.
    Returns mean(b - a) and a 95% interval, resampling tasks (clusters)."""
    tasks = list(pairs_by_task)
    if not tasks:
        return None

    def diff(sample):
        vals = [y - x for t in sample for x, y in pairs_by_task[t]]
        return sum(vals) / len(vals)

    rng = random.Random(seed)
    boots = sorted(diff([rng.choice(tasks) for _ in tasks]) for _ in range(n_boot))
    return {"diff": diff(tasks), "lo": boots[int(0.025 * n_boot)], "hi": boots[int(0.975 * n_boot) - 1]}
