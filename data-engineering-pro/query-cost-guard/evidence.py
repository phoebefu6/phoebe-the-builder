"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional. Nothing here is
a timing, so every section reproduces to the character."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import explore as E

PLAN, KEYS = "plan + footers", "plan + footers + keys"
BUDGETS = (0.5, 1.0, 2.0, 5.0, 10.0)


def grid_key(r: Dict[str, Any]) -> str:
    """Every guard's verdict on every query, and whether the query really was over budget or a runaway."""
    return json.dumps([[v["refuse"], v["over"], v["explodes"]] for v in r["q"].values()])


def seeds(n: int = 10) -> Dict[str, Any]:
    keys, under, missed = set(), 0.0, 0
    for s in range(1, n + 1):
        r = E.run(s)
        keys.add(grid_key(r))
        under = max([under] + [v["usd"] - v["est"][PLAN] for v in r["q"].values()])
        missed += len(E.score(r["q"])[PLAN]["missed_over"])
    return {"n": n, "distinct_grids": len(keys), "max_under_usd": round(under, 3), "missed_over": missed}


def sweep(q: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The same estimates judged at other budgets: does the plan guard's clean record depend on the $2 line?"""
    out = []
    for b in BUDGETS:
        over = {n for n, v in q.items() if v["usd"] > b}
        no = {n for n, v in q.items() if v["est"][PLAN] > b}
        out.append({"budget": b, "over": len(over), "missed": len(over - no), "refused_under": len(no - over)})
    return out


def build(n_seeds: int = 10) -> Tuple[str, Dict[str, Any]]:
    r = E.run(231)
    q, a = r["q"], E.ASSUMPTIONS
    sc = E.score(q)
    L: List[str] = ["query-cost-guard evidence (seed 231, fictional events)", ""]
    L.append(f"table: {r['rows']:,} events in {E.DAYS} daily partitions, {r['file_bytes'] / 1e6:.1f} MB on disk, payload "
             f"{r['payload_share']:.1%} of it; scaled to {a['table_tb']:g} TB at ${a['usd_per_tb']:g} per TB, budget "
             f"${a['budget_usd']:g} a query")
    L.append("")
    L.append("1. What each query really read, and what three estimators said before it ran (USD at 4 TB)")
    L.append(f"{'query':30s}{'actual':>8s}{'table':>8s}{'EXPLAIN':>9s}{'plan':>8s}   verdict")
    for n, v in q.items():
        e = v["est"]
        L.append(f"{n:30s}{v['usd']:8.2f}{e['table size']:8.2f}{e['EXPLAIN rows x width']:9.2f}{e[PLAN]:8.2f}   "
                 + ("OVER BUDGET" if v["over"] else "RUNAWAY JOIN" if v["explodes"] else "harmless"))
    L.append("")
    n_over, n_exp = sum(v["over"] for v in q.values()), sum(v["explodes"] for v in q.values())
    tot = sum(v["usd"] for v in q.values() if v["over"])
    L.append(f"2. Guard scoreboard ({n_over} over budget worth ${tot:.2f}, {n_exp} runaway joins, "
             f"{len(q) - n_over - n_exp} harmless)")
    L.append(f"{'guard':26s}{'over missed':>12s}{'USD let through':>17s}{'runaway missed':>16s}{'harmless refused':>18s}")
    for g, s in sc.items():
        L.append(f"{g:26s}{len(s['missed_over']):12d}{s['let_through_usd']:17.2f}{len(s['missed_explode']):16d}"
                 f"{len(s['refused_ok']):18d}")
    L.append("")
    L.append("3. Who each guard got wrong")
    for g, s in sc.items():
        L.append(f"{g}: passed {s['missed_over'] + s['missed_explode'] or 'nothing bad'}")
        L.append(f"{'':4s}refused harmless {s['refused_ok'] or 'none'}")
    L.append("")
    L.append("4. Where the plan estimate is loose (estimate / actual above 1.5x): all decided at run time")
    for n, x in E.bound_gaps(q):
        if x > 1.5:
            L.append(f"{n:30s} {x:7.1f}x  (estimated ${q[n]['est'][PLAN]:.2f}, read ${q[n]['usd']:.2f})")
    L.append("")
    L.append("5. Runaway joins: rows, not bytes")
    for n in ("self-join on customer", "one-day cross join", "same-day repeat buyers", "revenue by segment"):
        v = q[n]
        L.append(f"{n:30s} ${v['usd']:5.2f} scanned, {v['scan_rows']:>9,} rows in, peak {v['peak_rows']:>10,} rows "
                 f"({v['ratio']:.1f}x); planner expected a peak of {v['plan_peak_rows']:,}")
    L.append("")
    L.append("6. Budget sweep and seeds (plan + footers)")
    sw = sweep(q)
    for s in sw:
        L.append(f"budget ${s['budget']:>4g}: {s['over']:2d} queries over, {s['missed']} missed, "
                 f"{s['refused_under']} refused that came in under")
    sd = seeds(n_seeds)
    L.append(f"{sd['n']} seeds: {sd['distinct_grids']} distinct verdict grid, {sd['missed_over']} over-budget queries "
             f"missed, estimate never below actual by more than ${sd['max_under_usd']:.3f}")
    L.append("")
    import duckdb
    import sqlglot
    L.append(f"python {platform.python_version()}, duckdb {duckdb.__version__}, sqlglot {sqlglot.__version__}")
    return "\n".join(L) + "\n", {**r, "score": sc, "sweep": sw, "seeds": sd, "assumptions": a, "over_usd": tot}


if __name__ == "__main__":
    import os
    import sys

    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1)
    print(txt)
    sys.stdout.flush()
    os._exit(0)  # DuckDB holding a Python filesystem can hang interpreter shutdown
