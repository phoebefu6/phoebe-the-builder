"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
import subprocess
from typing import Any, Dict, List

import explore as E
import numpy as np

SEED, SEEDS = 223, range(1, 31)


def versions(rs: List[E.Reader]) -> str:
    import sqlite3

    import arrow
    import duckdb
    import pandas
    import polars

    got = {r.name: r for r in rs}
    pg = getattr(got.get("PostgreSQL to_timestamp"), "version", "absent")
    my = getattr(got.get("MySQL FROM_UNIXTIME"), "version", "absent")
    node = subprocess.run([E.NODE, "--version"], capture_output=True, text=True).stdout.strip() if E.NODE else "absent"
    return (f"pandas {pandas.__version__}, polars {polars.__version__}, arrow {arrow.__version__}, Node {node}, "
            f"SQLite {sqlite3.sqlite_version}, DuckDB {duckdb.__version__}, PostgreSQL {pg}, MySQL {my}, Python "
            f"{platform.python_version()}, {platform.system()} {platform.machine()}")


def table(seed: int, rules: List[E.Rule]) -> Dict[str, Dict[str, Dict[str, int]]]:
    cust = E.make_customers(np.random.default_rng(seed))
    return {f"{label}, stored as {u}": {r.name: E.scenario(r, cust[key], u) for r in rules}
            for label, key, u in E.COLUMNS}


def run() -> Dict[str, Any]:
    rs, servers = E.start_readers()
    try:
        ver = versions(rs)
        matrix = {inst: {r.name: {u: E.probe(r, sec * 10**9, u) for u in E.UNITS} for r in rs}
                  for inst, sec in E.PROBES.items()}
        notes = {r.name: r.note for r in rs}
    finally:
        E.stop_readers(rs, servers)
    rules = E.rules()
    sweep = {r.name: {u: E.sweep(r, u) for u in E.UNITS} for r in rules}
    rules.append(E.column_median_rule())
    return {"versions": ver, "notes": notes, "matrix": matrix, "rule_notes": {r.name: r.note for r in rules},
            "sweep": sweep, "scenario": table(SEED, rules), "seeds": [table(s, rules) for s in SEEDS]}


def days(seg: List[Any]) -> int:
    import datetime as dt

    return (dt.date.fromisoformat(seg[1]) - dt.date.fromisoformat(seg[0])).days + 1


def rng_(xs: List[int]) -> str:
    lo, hi = min(xs), max(xs)
    return f"{lo:,}" if lo == hi else f"{lo:,}-{hi:,}"


def write(res: Dict[str, Any]) -> str:
    L: List[str] = [f"epoch-unit-guess evidence - {res['versions']}", ""]
    L.append("1) ONE INSTANT WRITTEN IN FOUR UNITS, EACH READER'S DEFAULT CALL (outcome: what came back)")
    for inst, rows in res["matrix"].items():
        L.append(f"  instant {inst} UTC = {E.PROBES[inst]:,} s")
        for name, row in rows.items():
            L.append(f"    {name}  [{res['notes'][name]}]")
            for u, p in row.items():
                L.append(f"        written as {u:<3} {p['outcome']:<14} {p['raw']}")
        L.append(f"    outcome counts per unit (readers out of {len(rows)}):")
        for u in E.UNITS:
            t: Dict[str, int] = {}
            for row in rows.values():
                t[row[u]["outcome"]] = t.get(row[u]["outcome"], 0) + 1
            L.append(f"        written as {u:<3} " + ", ".join(f"{k} {v}" for k, v in sorted(t.items())))
        L.append("")
    L.append(f"2) UNIT-GUESSING RULES, EVERY DAY {E.SWEEP_FROM} TO {E.SWEEP_TO} (midnight UTC), PER TRUE UNIT")
    L.append("   ranges where the rule is not right; 'wrong' = a different instant returned with no error")
    for name, per in res["sweep"].items():
        L.append(f"  {name}  [{res['rule_notes'][name]}]")
        for u, segs in per.items():
            bad = [s for s in segs if s[2] != "right"]
            w = sum(days(s) for s in bad if s[2] == "wrong")
            rf = sum(days(s) for s in bad if s[2] == "refused")
            L.append(f"      true unit {u:<3} wrong days {w:>7,}  refused days {rf:>7,}  "
                     + ("; ".join(f"{s[2]} {s[0]}..{s[1]}" for s in bad) or "right on every day"))
    L.append("")
    L.append(f"3) CUSTOMER TABLE, Generator({SEED}): 3,000 fictional customers per column")
    for col, rows in res["scenario"].items():
        L.append(f"  {col}")
        for name, r in rows.items():
            L.append(f"      {name:<32} right {r['right']:>5,}  wrong {r['wrong']:>5,}  refused {r['refused']:>5,}")
    L.append("")
    L.append("4) 30 SEEDS (1-30), same table")
    for col in res["scenario"]:
        L.append(f"  {col}")
        for name in res["scenario"][col]:
            runs = [s[col][name] for s in res["seeds"]]
            L.append(f"      {name:<32} right {rng_([r['right'] for r in runs])}, wrong "
                     f"{rng_([r['wrong'] for r in runs])}, refused {rng_([r['refused'] for r in runs])}")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    import warnings

    warnings.simplefilter("ignore")
    res = run()
    txt = write(res)
    open("evidence.txt", "w").write(txt)
    json.dump(res, open("results.json", "w"), indent=1, default=str)
    print(txt)
