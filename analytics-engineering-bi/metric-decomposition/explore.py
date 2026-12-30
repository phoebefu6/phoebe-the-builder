"""Metric decomposition: one change in a product of drivers, split between the drivers by every common bridge.

All data is fictional and seeded. There is no true split of a joint change, so the methods are compared with each
other, never against a "right answer".
"""

from __future__ import annotations

from itertools import permutations
from typing import Dict, Optional, Sequence

import numpy as np

DRIVERS = ["visits", "conversion", "order value"]
BASE = (100_000.0, 0.03, 60.0)


def make_pairs(n: int = 5000, sd: float = 0.10, seed: int = 11, base: Sequence[float] = BASE):
    """n before/after pairs. Each driver changes independently by a log-normal factor with spread sd."""
    rng = np.random.default_rng(seed)
    k = len(base)
    before = np.array(base) * np.exp(rng.normal(0, 0.3, (n, k)))
    return before, before * np.exp(rng.normal(0, sd, (n, k)))


def _others(x: np.ndarray, i: int) -> np.ndarray:
    return np.delete(x, i, axis=1).prod(axis=1)


def one_at_a_time(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Change one driver, hold the rest at the BEFORE value. Does not add up to the total change."""
    return np.column_stack([(a[:, i] - b[:, i]) * _others(b, i) for i in range(b.shape[1])])


def after_base(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Change one driver, hold the rest at the AFTER value. Does not add up either, with the opposite residual."""
    return np.column_stack([(a[:, i] - b[:, i]) * _others(a, i) for i in range(b.shape[1])])


def rescaled(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """One-at-a-time, then stretched pro rata so the bars add up to the total change."""
    c = one_at_a_time(b, a)
    total = a.prod(axis=1) - b.prod(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return c * (total / c.sum(axis=1))[:, None]


def waterfall(b: np.ndarray, a: np.ndarray, order: Sequence[int]) -> np.ndarray:
    """The slide bridge: switch drivers from before to after one by one in the given order. Adds up exactly."""
    cur, out = b.copy(), np.zeros_like(b, dtype=float)
    for i in order:
        nxt = cur.copy()
        nxt[:, i] = a[:, i]
        out[:, i] = nxt.prod(axis=1) - cur.prod(axis=1)
        cur = nxt
    return out


def all_orders(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Waterfall under every order: shape (orders, n, k)."""
    return np.array([waterfall(b, a, p) for p in permutations(range(b.shape[1]))])


def shapley(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """The average waterfall over every order. Adds up exactly and has no order to choose."""
    return all_orders(b, a).mean(axis=0)


def lmdi(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Log-mean Divisia: log change of the driver times the log mean of the metric. Adds up exactly.
    Undefined (nan) when any driver is zero or negative in either period."""
    v0, v1 = b.prod(axis=1), a.prod(axis=1)
    ok = (b > 0).all(axis=1) & (a > 0).all(axis=1)
    out = np.full(b.shape, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        lm = np.where(np.isclose(v1, v0), v0, (v1 - v0) / np.log(v1 / v0))
        out[ok] = (lm[:, None] * np.log(a / b))[ok]
    return out


METHODS = {"one_at_a_time": one_at_a_time, "after_base": after_base, "rescaled": rescaled, "shapley": shapley,
           "lmdi": lmdi}


def top(c: np.ndarray) -> np.ndarray:
    """Index of the driver with the largest absolute bar."""
    return np.abs(c).argmax(axis=1)


def order_report(b: np.ndarray, a: np.ndarray) -> Dict[str, np.ndarray]:
    """Per pair: do the orders name different top drivers, and how far does the widest bar swing (share of the total)."""
    w = all_orders(b, a)
    tops = np.abs(w).argmax(axis=2)
    total = np.abs(a.prod(axis=1) - b.prod(axis=1))
    swing = (w.max(axis=0) - w.min(axis=0)).max(axis=1) / total
    sign = (np.sign(w).max(axis=0) != np.sign(w).min(axis=0)).any(axis=1)
    return {"split_top": (tops != tops[0]).any(axis=0), "swing": swing, "sign_flip": sign}


def make_path(n: int = 2000, months: int = 12, sd_month: float = 0.05, seed: int = 21,
              base: Sequence[float] = BASE) -> np.ndarray:
    """n fictional shops followed for months + 1 month-ends: shape (n, months + 1, k). Random walk in logs."""
    rng = np.random.default_rng(seed)
    k = len(base)
    start = np.array(base) * np.exp(rng.normal(0, 0.3, (n, 1, k)))
    steps = np.concatenate([np.zeros((n, 1, k)), rng.normal(0, sd_month, (n, months, k))], axis=1)
    return start * np.exp(np.cumsum(steps, axis=1))


def chained(method, path: np.ndarray) -> np.ndarray:
    """Sum of the month-by-month bridges along a path."""
    return sum(method(path[:, t], path[:, t + 1]) for t in range(path.shape[1] - 1))


def make_lines(n: int = 300, seed: int = 31, new_share: float = 0.06):
    """Fictional product lines: profit = units x price x margin rate. Some lines are new (zero units before) and
    some have a zero or negative margin rate in one of the two periods."""
    rng = np.random.default_rng(seed)
    units = np.round(rng.lognormal(np.log(800), 0.8, n))
    price = np.round(rng.lognormal(np.log(40), 0.5, n), 2)
    margin = np.round(rng.normal(0.10, 0.08, n), 3)
    b = np.column_stack([units, price, margin])
    a = np.column_stack([np.round(units * np.exp(rng.normal(0.05, 0.25, n))),
                         np.round(price * np.exp(rng.normal(0, 0.05, n)), 2),
                         np.round(margin + rng.normal(0, 0.04, n), 3)])
    b[rng.random(n) < new_share, 0] = 0.0
    return b, a


def merge(x: np.ndarray, i: int, j: int) -> np.ndarray:
    """Multiply drivers i and j into one column (kept at position i)."""
    out = np.delete(x, j, axis=1).astype(float)
    out[:, i] = x[:, i] * x[:, j]
    return out


def bridge_table(before: Sequence[float], after: Sequence[float], names: Optional[Sequence[str]] = None) -> Dict:
    """Every method on one before/after pair, for the app and the worked example."""
    b, a = np.array([before], dtype=float), np.array([after], dtype=float)
    w = all_orders(b, a)[:, 0, :]
    rows = {m: f(b, a)[0] for m, f in METHODS.items()}
    rows["waterfall_low"], rows["waterfall_high"] = w.min(axis=0), w.max(axis=0)
    tops = sorted(set(np.abs(w).argmax(axis=1).tolist()))
    return {"names": list(names or DRIVERS), "total": float(a.prod() - b.prod()), "rows": rows, "waterfall_tops": tops,
            "orders": w}


def merge_sum(c: np.ndarray, i: int = 1, j: int = 2) -> np.ndarray:
    """Add the bars of drivers i and j into one column, to compare a 4-driver bridge with the 3-driver one."""
    out = np.delete(c, j, axis=1)
    out[:, i] = c[:, i] + c[:, j]
    return out
