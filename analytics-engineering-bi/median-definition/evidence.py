"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the tickets are fictional
and every reader was run rather than modelled."""

from __future__ import annotations

import json
import math
import platform
import sqlite3
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import pandas as pd
import polars as pl
import pyarrow as pa

SIZES = [10, 20, 50, 100, 1000, 10_000]
REPS = 1000
TEAMS = 200
LIMIT = 90.0


def true_q(p: float) -> float:
    z = {0.5: 0.0, 0.95: 1.6448536269514722, 0.99: 2.3263478740408408}[p]
    return E.TRUE_MEDIAN * math.exp(E.LOG_SD * z)


def share_above(q: np.ndarray) -> np.ndarray:
    """Exact chance that a NEW ticket takes longer than q hours."""
    z = np.log(np.asarray(q) / E.TRUE_MEDIAN) / E.LOG_SD
    return np.array([0.5 * math.erfc(v / math.sqrt(2)) for v in np.atleast_1d(z)])


def section_small() -> List[str]:
    x = np.array(E.SMALL, dtype=float)
    cols = [E.read_all(x, p) for p in (0.5, 0.9, 0.95)]
    out = ["hours: " + " ".join(f"{v:.0f}" for v in x), f"{'':40s} {'p50':>7s} {'p90':>7s} {'p95':>7s}"]
    out += [f"{name:40s} " + " ".join(f"{c[k]:7.2f}" for c in cols) for k, name in E.READERS.items()]
    out.append("different answers (to 0.01)              "
               + " ".join(f"{len({round(v, 2) for v in c.values()}):7d}" for c in cols))
    return out


def section_named_median() -> List[str]:
    return [f"{k:32s} {v:6.2f}" for k, v in E.median_calls(np.array(E.SMALL)).items()]


def section_types() -> List[str]:
    x = np.array(E.SMALL, dtype=float)
    cols = [E.by_type(x, p) for p in (0.5, 0.9, 0.95)]
    return [f"type {t} {m:27s} " + " ".join(f"{c[t]:7.2f}" for c in cols) for t, m in E.TYPES.items()]


def section_parity() -> List[str]:
    """Which definitions leave the textbook median (middle value, or mean of the middle two)?"""
    rng = np.random.default_rng(239)
    off = {par: {t: 0 for t in E.TYPES} for par in ("odd", "even")}
    for par, add in (("odd", 1), ("even", 0)):
        for _ in range(REPS):
            x = E.column(rng, 2 * int(rng.integers(2, 60)) + add)
            med = float(np.median(x))
            for t, v in E.by_type(x, 0.5).items():
                off[par][t] += abs(v - med) > 1e-9 * med
    ties = [(n, float(E.type3(np.arange(1.0, n + 1), 0.5)),
             float(np.quantile(np.arange(1.0, n + 1), 0.5, method="closest_observation"))) for n in (3, 5, 7, 9)]
    note = "type 3 median of 1..n, paper vs this NumPy: " + ", ".join(f"n={n} {a:.0f} vs {b:.0f}" for n, a, b in ties)
    return [f"{par:4s} n: " + "  ".join(f"type {t} {c / REPS:4.0%}" for t, c in d.items()) for par, d in off.items()] + [note]


def size_study() -> Dict[str, Dict[int, Dict[str, float]]]:
    res: Dict[str, Dict[int, Dict[str, float]]] = {}
    for p in (0.5, 0.95, 0.99):
        res[str(p)] = {}
        for n in SIZES:
            rng = np.random.default_rng([239, n])
            x = np.sort(E.column(rng, n * REPS).reshape(REPS, n), axis=1)
            q = np.array(list(E.quantile_types(x, p, 1).values())) / true_q(p)
            res[str(p)][n] = {"spread": float(np.median(q.max(0) - q.min(0))), "noise": float(q[6].std())}
    return res


def section_size(st: Dict[str, Dict[int, Dict[str, float]]]) -> List[str]:
    out = ["gap = highest minus lowest of the nine types; noise = sd of type 7 between samples; both % of the true value"]
    for p, by in st.items():
        out += [f"p{float(p) * 100:.0f}  n {n:6,d}   gap {r['spread']:7.2%}   noise {r['noise']:7.2%}"
                for n, r in by.items()]
    return out


def promise_study() -> Dict[int, Dict[int, float]]:
    res: Dict[int, Dict[int, float]] = {}
    for n in (20, 100, 1000):
        rng = np.random.default_rng([2390, n])
        x = E.column(rng, n * 20_000 if n < 1000 else n * 4000).reshape(-1, n)
        res[n] = {t: float(share_above(v).mean()) for t, v in E.quantile_types(x, 0.95, 1).items()}
    return res


def section_promise(pr: Dict[int, Dict[int, float]]) -> List[str]:
    out = ["share of NEW tickets that take longer than the reported p95 (the name promises 5%)",
           f"{'':34s}" + "".join(f"{f'n={n}':>9s}" for n in pr)]
    return out + [f"type {t} {m:27s} " + "".join(f"{pr[n][t]:9.2%}" for n in pr) for t, m in E.TYPES.items()]


def teams_study() -> Dict[int, Dict[str, Any]]:
    res: Dict[int, Dict[str, Any]] = {}
    for n in (20, 100, 1000):
        rng = np.random.default_rng([23900, n])
        ans, truly = [], 0
        for _ in range(TEAMS):
            scale = float(rng.lognormal(0, 0.15))
            truly += scale * true_q(0.95) <= LIMIT
            ans.append(E.read_all(E.column(rng, n, scale), 0.95))
        ok = {k: [a[k] <= LIMIT for a in ans] for k in E.READERS}
        split = sum(len({ok[k][i] for k in ok}) == 2 for i in range(TEAMS))
        res[n] = {"passes": {k: sum(v) for k, v in ok.items()}, "split": split, "truly": truly}
    return res


def section_teams(tm: Dict[int, Dict[str, Any]]) -> List[str]:
    out = [f"teams passing 'p95 is at most {LIMIT:.0f} hours', out of {TEAMS}",
           f"{'':40s}" + "".join(f"{f'n={n}':>8s}" for n in tm)]
    out += [f"{name:40s}" + "".join(f"{r['passes'][k]:8d}" for r in tm.values()) for k, name in E.READERS.items()]
    out.append(f"{'(teams whose TRUE p95 is within target)':40s}" + "".join(f"{r['truly']:8d}" for r in tm.values()))
    return out + [f"{'teams where the readers disagree':40s}" + "".join(f"{r['split']:8d}" for r in tm.values())]


def section_traps() -> List[str]:
    out = []
    for n in (20, 1000, 100_000):
        q = E.read_all(E.two_groups(np.random.default_rng([7, n]), n), 0.5)
        out.append(f"two groups, n {n:7,d}: median {min(q.values()):5.2f} to {max(q.values()):5.2f} hours; pandas "
                   f"{q['pandas']:5.2f}, DuckDB quantile {q['duck_disc']:5.2f}, polars quantile {q['polars']:5.2f}")
    nan = float("nan")
    out.append("column 1 2 3 4 NaN NaN NaN")
    out += [f"  {k:28s} {v:5.2f}" for k, v in E.nan_medians([1.0, 2.0, 3.0, 4.0, nan, nan, nan]).items()]
    out += [f"DuckDB median of 10.01 and 10.02 as {k:13s} {v}" for k, v in E.decimal_medians("10.01", "10.02").items()]
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    st, pr, tm = size_study(), promise_study(), teams_study()
    sections = [
        ("Twelve fictional tickets, ten readers, three percentiles", section_small()),
        ("The same twelve tickets: functions named median, and the 50% quantile beside them", section_named_median()),
        ("The nine Hyndman-Fan definitions on the same tickets (p50, p90, p95)", section_types()),
        (f"How often each type leaves the textbook median, {REPS} columns each", section_parity()),
        (f"Definition gap against sampling noise, {REPS} columns per size", section_size(st)),
        ("What a reported p95 promises about the next ticket", section_promise(pr)),
        ("The decision: which teams meet the target?", section_teams(tm)),
        ("Three columns where size does not help", section_traps()),
    ]
    env = (f"python {platform.python_version()}, duckdb {duckdb.__version__}, sqlite {sqlite3.sqlite_version}, pandas "
           f"{pd.__version__}, polars {pl.__version__}, pyarrow {pa.__version__}, numpy {np.__version__}")
    text = "median-definition evidence (seeded; fictional tickets, real engines)\n" + env + "\n"
    for i, (title, lines) in enumerate(sections, 1):
        text += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    return text, {"size": st, "promise": pr, "teams": tm}


def main() -> None:
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)


if __name__ == "__main__":
    main()
