"""Cost per COMPLETED task for an LLM workflow, not cost per token.

A fictional support workflow (three task types) runs on four fictional model tiers. A task is done when a correct answer
reaches the customer, by the model or by a person. Every attempt pays tokens; a validator catches some wrong answers
(and flags some right ones); flagged answers are retried with the error appended, then handed to a person. Wrong
answers the validator misses reach the customer and cost a reopened ticket. All rates and accuracies are illustrative.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

SEED = 235
N_TASKS = 20_000

# $ per million tokens (input, output). Illustrative tiers, not any vendor's price list.
MODELS: Dict[str, Tuple[float, float]] = {
    "premium-large": (15.0, 75.0),
    "balanced-mid": (3.0, 15.0),
    "fast-small": (0.8, 4.0),
    "budget-nano": (0.1, 0.4),
}
# task type: (share of volume, input tokens, output tokens)
TASKS: Dict[str, Tuple[float, int, int]] = {
    "extract": (0.5, 3_000, 300),
    "summarise": (0.3, 6_000, 500),
    "resolve": (0.2, 8_000, 1_200),
}
# P(first attempt is correct)
ACCURACY: Dict[str, Dict[str, float]] = {
    "premium-large": {"extract": 0.97, "summarise": 0.95, "resolve": 0.90},
    "balanced-mid": {"extract": 0.95, "summarise": 0.91, "resolve": 0.78},
    "fast-small": {"extract": 0.90, "summarise": 0.82, "resolve": 0.55},
    "budget-nano": {"extract": 0.80, "summarise": 0.65, "resolve": 0.30},
}
ASSUMPTIONS: Dict[str, float] = {
    "detect": 0.70,  # validator catches this share of wrong answers
    "false_alarm": 0.03,  # ...and flags this share of right ones
    "sticky": 0.5,  # a failed task is beyond this model with this probability: every retry fails too
    "retries": 2,  # retries on the same model after a flag
    "retry_overhead": 200,  # tokens of error message appended to a retry (plus the failed output)
    "human_fix": 4.00,  # a person handles a flagged task: 6 min at $40/h
    "escape": 15.00,  # a wrong answer reaches the customer: reopened ticket, apology, correction
}
CASCADE = ["budget-nano", "balanced-mid", "premium-large"]


def token_cost(model: str, tin: float, tout: float) -> float:
    pin, pout = MODELS[model]
    return (tin * pin + tout * pout) / 1e6


def list_price(model: str) -> float:
    """Blended $/Mtok at the workflow's own token mix: what a price comparison page would show."""
    tin = sum(s * i for s, i, _ in TASKS.values())
    tout = sum(s * o for s, _, o in TASKS.values())
    return token_cost(model, tin, tout) / (tin + tout) * 1e6


def run_task(rng: np.random.Generator, chain: List[str], task: str, a: Dict[str, float]) -> Dict[str, float]:
    """One task through a chain of models. Single-model policy: chain = [m]*(1+retries), retries carry context."""
    _, tin, tout = TASKS[task]
    out = {"tokens": 0.0, "calls": 0.0, "human": 0.0, "escape": 0.0, "escaped": 0.0, "to_human": 0.0}
    hard: Dict[str, bool] = {}
    prev: Optional[str] = None
    for m in chain:
        extra = tout + a["retry_overhead"] if m == prev else 0  # a retry sees its own failed output and the error
        out["tokens"] += token_cost(m, tin + extra, tout)
        out["calls"] += 1
        ok = (not hard.get(m, False)) and rng.random() < ACCURACY[m][task]
        if not ok and m not in hard:
            hard[m] = rng.random() < a["sticky"]
        flagged = rng.random() < (a["false_alarm"] if ok else a["detect"])
        if not flagged:
            if not ok:
                out["escape"] += a["escape"]
                out["escaped"] = 1.0
            return out
        prev = m
    out["human"] += a["human_fix"]
    out["to_human"] = 1.0
    return out


def policies(a: Optional[Dict[str, float]] = None) -> Dict[str, List[str]]:
    a = a or ASSUMPTIONS
    k = 1 + int(a["retries"])
    p = {m: [m] * k for m in MODELS}
    p["cascade nano>mid>large"] = list(CASCADE)
    return p


def simulate(chain_of, n: int = N_TASKS, seed: int = SEED, a: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """chain_of: list of models, or a dict task -> list (routing). Same task sequence for every policy (common seed)."""
    a = a or ASSUMPTIONS
    rng = np.random.default_rng(seed)
    names = list(TASKS)
    kinds = rng.choice(len(names), size=n, p=[TASKS[t][0] for t in names])
    tot = {"tokens": 0.0, "calls": 0.0, "human": 0.0, "escape": 0.0, "escaped": 0.0, "to_human": 0.0}
    for k in kinds:
        t = names[k]
        chain = chain_of[t] if isinstance(chain_of, dict) else chain_of
        r = run_task(rng, chain, t, a)
        for key in tot:
            tot[key] += r[key]
    res = {key: v / n for key, v in tot.items()}
    res["total"] = res["tokens"] + res["human"] + res["escape"]
    res["token_share"] = res["tokens"] / res["total"]
    return res


def by_task(a: Optional[Dict[str, float]] = None, seed: int = SEED, n: int = N_TASKS) -> Dict[str, Dict[str, float]]:
    """Fully loaded $/task for each policy restricted to one task type."""
    a = a or ASSUMPTIONS
    out: Dict[str, Dict[str, float]] = {}
    for t in TASKS:
        saved = dict(TASKS)
        TASKS.clear()
        TASKS[t] = (1.0, saved[t][1], saved[t][2])
        try:
            out[t] = {name: simulate(ch, n=n // 2, seed=seed, a=a)["total"] for name, ch in policies(a).items()}
        finally:
            TASKS.clear()
            TASKS.update(saved)
    return out


def routed(a: Optional[Dict[str, float]] = None, seed: int = SEED) -> Dict[str, List[str]]:
    """Send each task type to the policy with the lowest fully loaded cost on that type."""
    a = a or ASSUMPTIONS
    pol = policies(a)
    return {t: pol[min(c, key=c.get)] for t, c in by_task(a, seed).items()}


def expected_single(model: str, a: Dict[str, float]) -> float:
    """Closed form for a single model with NO retries: the test oracle for simulate()."""
    tot = 0.0
    for t, (s, tin, tout) in TASKS.items():
        p = ACCURACY[model][t]
        tok = token_cost(model, tin, tout)
        flag = p * a["false_alarm"] + (1 - p) * a["detect"]
        tot += s * (tok + flag * a["human_fix"] + (1 - p) * (1 - a["detect"]) * a["escape"])
    return tot


def table(a: Optional[Dict[str, float]] = None, seed: int = SEED, n: int = N_TASKS) -> Dict[str, Dict[str, float]]:
    a = a or ASSUMPTIONS
    pol = dict(policies(a))
    pol["routed by completed-task cost"] = routed(a, seed)
    return {name: simulate(ch, n=n, seed=seed, a=a) for name, ch in pol.items()}


def detect_sweep(levels=(0.3, 0.5, 0.7, 0.9, 0.99), seed: int = SEED, n: int = 10_000) -> List[Tuple[float, str, float]]:
    out = []
    for d in levels:
        a = dict(ASSUMPTIONS, detect=d)
        res = {name: simulate(ch, n=n, seed=seed, a=a)["total"] for name, ch in policies(a).items()}
        best = min(res, key=res.get)
        out.append((d, best, res[best]))
    return out
