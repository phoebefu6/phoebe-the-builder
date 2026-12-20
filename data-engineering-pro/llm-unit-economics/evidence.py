"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the workflow, the model tiers,
their prices and accuracies are fictional (see explore.py)."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E


def section_price_vs_cost(t: Dict[str, Dict[str, float]]) -> List[str]:
    out = [f"{'policy':30s} {'$/Mtok':>7s} {'calls':>6s} {'tokens':>8s} {'$/done task':>11s} {'tokens %':>8s}"]
    for name, r in t.items():
        lp = f"{E.list_price(name):7.2f}" if name in E.MODELS else f"{'-':>7s}"
        out.append(f"{name:30s} {lp} {r['calls']:6.2f} {r['tokens']:8.4f} {r['total']:11.4f} {r['token_share']:8.1%}")
    tok = min(E.MODELS, key=E.list_price)
    done = min(t, key=lambda k: t[k]["total"])
    out.append(f"cheapest per token: {tok} ({E.list_price('premium-large') / E.list_price(tok):.0f}x cheaper than "
               f"premium-large); cheapest per completed task: {done}")
    out.append(f"budget-nano costs {t['budget-nano']['total'] / t['premium-large']['total']:.1f}x premium-large per "
               f"completed task")
    return out


def section_where(t: Dict[str, Dict[str, float]]) -> List[str]:
    out = [f"{'policy':30s} {'tokens':>8s} {'people':>8s} {'escapes':>8s} {'escaped %':>9s} {'to person %':>11s}"]
    for name, r in t.items():
        out.append(f"{name:30s} {r['tokens']:8.4f} {r['human']:8.4f} {r['escape']:8.4f} {r['escaped']:9.2%} "
                   f"{r['to_human']:11.2%}")
    return out


def section_retries() -> List[str]:
    out = [f"{'model':16s} {'$/task r=0':>10s} {'$/task r=2':>10s} {'escaped r=0':>11s} {'escaped r=2':>11s}"]
    for m in E.MODELS:
        r0 = E.simulate([m], a=dict(E.ASSUMPTIONS, retries=0))
        r2 = E.simulate([m] * 3)
        out.append(f"{m:16s} {r0['total']:10.4f} {r2['total']:10.4f} {r0['escaped']:11.2%} {r2['escaped']:11.2%}")
    return out


def sweep(key: str, levels) -> List[str]:
    out = []
    for x in levels:
        a = dict(E.ASSUMPTIONS, **{key: x})
        r = {n: E.simulate(c, n=10_000, a=a)["total"] for n, c in E.policies(a).items()}
        b = min(r, key=r.get)
        out.append(f"{key}={x:<5} cheapest {b:24s} {r[b]:.4f}  premium-large {r['premium-large']:.4f}  "
                   f"cascade {r['cascade nano>mid>large']:.4f}")
    return out


def section_seeds() -> List[str]:
    out = []
    for s in range(1, 11):
        t = {n: E.simulate(c, n=10_000, seed=s)["total"] for n, c in E.policies().items()}
        best = min(t, key=t.get)
        out.append(f"seed {s:2d}: cheapest {best:16s} {t[best]:.4f}  nano/large {t['budget-nano'] / t['premium-large']:.2f}x")
    return out


def build() -> Any:
    t = E.table()
    sections = [
        ("Price per token vs cost per completed task", section_price_vs_cost(t)),
        ("Where the money goes, $ per task", section_where(t)),
        ("What retries buy", section_retries()),
        ("Validator catch rate", sweep("detect", (0.3, 0.5, 0.7, 0.9, 0.99))),
        ("Cost of a wrong answer reaching the customer", sweep("escape", (0.0, 1.0, 2.0, 3.0, 5.0, 15.0))),
        ("Other seeds", section_seeds()),
    ]
    head = f"llm-unit-economics evidence, seed {E.SEED}, {E.N_TASKS:,} tasks, python {platform.python_version()}"
    txt = head + "\n\n" + "\n\n".join(f"{i}. {title}\n" + "\n".join(lines) for i, (title, lines) in
                                       enumerate(sections, 1)) + "\n"
    payload = {"table": t, "list_price": {m: E.list_price(m) for m in E.MODELS},
               "escape_sweep": {x: {n: E.simulate(c, n=10_000, a=dict(E.ASSUMPTIONS, escape=x))["total"]
                                    for n, c in E.policies().items()} for x in (0.0, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0)}}
    return txt, payload


if __name__ == "__main__":
    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1)
    print(txt)
