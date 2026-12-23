"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the store chain is
fictional, the Berkeley table is real, and every reader was run rather than modelled."""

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

MONTHS = 200


def pct(x: float) -> str:
    return "   nan" if math.isnan(x) else f"{x * 100:6.2f}"


def section_one_month() -> List[str]:
    df = E.make_month(0)
    truth = E.true_rate(df)
    out = [f"{len(df)} rows, {int((df.visits == 0).sum())} closed store-days, {df.visits.sum():,} visits, "
           f"{df.orders.sum():,} orders"]
    for k, v in E.read_all(df).items():
        out.append(f"{E.READERS[k]:42s} {pct(v)}%  {'' if math.isnan(v) else f'{(v - truth) * 100:+6.2f} pp'}".rstrip())
    return out


def section_formats() -> List[str]:
    df = E.make_month(0)
    g = df.groupby("format", sort=False)[["visits", "orders"]].sum()
    return [f"{f:9s} {r.visits / g.visits.sum():6.1%} of visits   converts {r.orders / r.visits:6.2%}"
            for f, r in g.iterrows()]


def worlds_study() -> Dict[str, Dict[str, List[float]]]:
    res: Dict[str, Dict[str, List[float]]] = {}
    for w in E.WORLDS:
        res[w] = {k: [] for k in E.READERS}
        for m in range(MONTHS):
            df = E.make_month(m, w)
            t = E.true_rate(df)
            for k, v in E.read_all(df).items():
                res[w][k].append((v - t) * 100)
    return res


def section_worlds(st: Dict[str, Dict[str, List[float]]]) -> List[str]:
    out = []
    for w, by in st.items():
        out.append(f"[{w}]")
        for k, name in E.READERS.items():
            g = np.array(by[k])
            bad = np.isnan(g)
            if bad.any():
                out.append(f"  {name:42s} nan in {bad.mean():.1%} of months")
            else:
                out.append(f"  {name:42s} mean {g.mean():+7.2f} pp   worst {g[np.abs(g).argmax()]:+7.2f} pp")
    return out


def section_identity() -> List[str]:
    worst = 0.0
    for w in E.WORLDS:
        for m in range(MONTHS):
            a, b = E.gap_identity(E.make_month(m, w))
            worst = max(worst, abs(a - b))
    a, b = E.gap_identity(E.make_month(0))
    return [f"month 0: gap {a * 100:+.4f} pp, -cov(visits, rate)/mean(visits) {b * 100:+.4f} pp",
            f"largest disagreement over {MONTHS * len(E.WORLDS)} months below 1e-12: {worst < 1e-12}"]


def section_grain() -> List[str]:
    df = E.make_month(0)
    out = [f"SUM / SUM at every grain {pct(E.true_rate(df))}%"]
    for name, (n, v) in E.average_by_grain(df).items():
        out.append(f"average of {n:4d} correct {name:12s} rates {pct(v)}%")
    return out


def direction_study() -> Dict[str, Any]:
    """Month pairs of the SAME stores: every true rate moves by one common lift; kiosk traffic moves too, or (the
    control) stays put."""
    rng = np.random.default_rng(238)
    pts: Dict[str, List[Tuple[float, float]]] = {"kiosk traffic moves": [], "kiosk traffic fixed": []}
    for m in range(MONTHS):
        a = E.make_month(m)
        lift, traffic = float(rng.normal(1, 0.03)), float(rng.lognormal(0, 0.3))
        for name, tr in (("kiosk traffic moves", traffic), ("kiosk traffic fixed", 1.0)):
            b = E.make_month(m, lift=lift, kiosk_traffic=tr, days_seed=1)
            pts[name].append(((E.true_rate(b) - E.true_rate(a)) * 100, float(b.rate.mean() - a.rate.mean()) * 100))
    return pts


def section_direction(d: Dict[str, Any]) -> List[str]:
    out = []
    for name, pairs in d.items():
        p = np.array(pairs)
        flip = np.sign(p[:, 0]) != np.sign(p[:, 1])
        out.append(f"{name}: opposite directions in {flip.sum()} of {MONTHS} month pairs ({flip.mean():.1%}); largest "
                   f"true move among them {np.abs(p[flip, 0]).max():.2f} pp; median true move over all pairs "
                   f"{np.median(np.abs(p[:, 0])):.2f} pp")
    return out


def section_berkeley() -> List[str]:
    d = E.berkeley()
    out = [f"{int(d.men_n.sum() + d.women_n.sum()):,} applicants: {int(d.men_n.sum()):,} men, "
           f"{int(d.women_n.sum()):,} women"]
    for r in d.itertuples():
        out.append(f"dept {r.dept}  men {r.men:6.1%} of {r.men_n:4d}   women {r.women:6.1%} of {r.women_n:4d}   "
                   f"women minus men {(r.women - r.men) * 100:+6.1f} pp")
    out.append(f"women's rate is higher in {int((d.women > d.men).sum())} of 6 departments")
    for name, (m, w) in E.berkeley_totals().items():
        out.append(f"{name:33s} men {m:6.1%}  women {w:6.1%}  women minus men {(w - m) * 100:+6.1f} pp")
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    st, dr = worlds_study(), direction_study()
    sections = [
        ("One fictional month (seed 0): eleven readers of 'overall conversion'", section_one_month()),
        ("The same month by store format", section_formats()),
        (f"Gap to SUM/SUM over {MONTHS} months in three worlds", section_worlds(st)),
        ("The gap is a covariance", section_identity()),
        ("Correct rows, then a plain average, at five grains of the same month", section_grain()),
        ("Month over month: does AVG(rate) move the same way as the true rate?", section_direction(dr)),
        ("A real table: Berkeley admissions, 1973", section_berkeley()),
    ]
    env = (f"python {platform.python_version()}, duckdb {duckdb.__version__}, sqlite {sqlite3.sqlite_version}, "
           f"pandas {pd.__version__}, numpy {np.__version__}")
    text = "average-of-averages evidence (seeded; fictional chain, real engines, real Berkeley table)\n" + env + "\n"
    for i, (title, lines) in enumerate(sections, 1):
        text += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    res = {"months": MONTHS, "pairs": dr,
           "gaps": {w: {k: [None if math.isnan(x) else round(x, 6) for x in v] for k, v in by.items()}
                    for w, by in st.items()}}
    return text, res


def main() -> None:
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"))
    print(text)


if __name__ == "__main__":
    main()
