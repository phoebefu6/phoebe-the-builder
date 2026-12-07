"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import datetime as dt
import json
import platform
import subprocess
from typing import Any, Dict, List

import explore as E
import numpy as np

SEED, SEEDS = 222, range(1, 31)


def versions(engs: List[E.Engine]) -> str:
    import sqlite3

    import arrow
    import dateutil
    import duckdb
    import pandas
    import polars
    import pyarrow

    got = {e.name: e for e in engs}
    pg = getattr(got.get("PostgreSQL MDY"), "version", "absent")
    my = getattr(got.get("MySQL strict"), "version", "absent")
    node = subprocess.run([E.NODE, "--version"], capture_output=True, text=True).stdout.strip() if E.NODE else "absent"
    return (f"dateutil {dateutil.__version__}, pandas {pandas.__version__}, polars {polars.__version__}, pyarrow "
            f"{pyarrow.__version__}, arrow {arrow.__version__}, Node {node}, SQLite {sqlite3.sqlite_version}, DuckDB "
            f"{duckdb.__version__}, PostgreSQL {pg}, MySQL {my}, Python {platform.python_version()}, "
            f"{platform.system()} {platform.machine()}")


def run() -> Dict[str, Any]:
    engs, servers = E.start_engines()
    try:
        ver = versions(engs)
        matrix = {e.name: {s: E.probe(e, s) for s in E.PROBES} for e in engs}
        notes = {e.name: e.note for e in engs}
        dates, amt = E.make_orders(np.random.default_rng(SEED))
        main = {lay: {e.name: E.scenario(e, dates, amt, lay) for e in engs} for lay in E.LAYOUTS}
        seeds: Dict[str, Dict[str, List[Dict[str, Any]]]] = {lay: {e.name: [] for e in engs} for lay in E.LAYOUTS}
        amb, first_amb = [], 0
        for s in SEEDS:
            d, a = E.make_orders(np.random.default_rng(s))
            amb.append(E.ambiguous_share(d))
            first_amb += d[0].day <= 12
            for lay in E.LAYOUTS:
                for e in engs:
                    seeds[lay][e.name].append(E.scenario(e, d, a, lay))
    finally:
        E.stop_engines(engs, servers)
    return {"versions": ver, "run_date": dt.date.today().isoformat(), "notes": notes, "matrix": matrix,
            "scenario": main, "scenario_first_row": dates[0].isoformat(),
            "scenario_ambiguous_share": E.ambiguous_share(dates), "seeds": seeds,
            "seed_ambiguous_share": [min(amb), max(amb)], "seed_first_row_ambiguous": int(first_amb)}


def rng_(xs: List[float]) -> str:
    lo, hi = min(xs), max(xs)
    return f"{lo:,}" if lo == hi else f"{lo:,}-{hi:,}"


def write(res: Dict[str, Any]) -> str:
    L: List[str] = [f"date-parser-ambiguity evidence - {res['versions']}", f"run date {res['run_date']} "
                    "(a reader that fills a missing field from today shows it here)", ""]
    L.append("1) ONE STRING, EACH READER (outcome: returned value)")
    for name, row in res["matrix"].items():
        L.append(f"  {name}  [{res['notes'][name]}]")
        for s, p in row.items():
            L.append(f"      {s:<13} {p['outcome']:<11} {p['raw']}")
    L.append("")
    L.append("   outcome counts per string (readers out of %d):" % len(res["matrix"]))
    for s in E.PROBES:
        t: Dict[str, int] = {}
        for row in res["matrix"].values():
            t[row[s]["outcome"]] = t.get(row[s]["outcome"], 0) + 1
        L.append(f"      {s:<13} " + ", ".join(f"{k} {v}" for k, v in sorted(t.items(), key=lambda kv: E.OUTCOMES.index(kv[0]))))
    L.append("")
    L.append(f"2) ORDER FILE, Generator({SEED}): 2,000 fictional 2026 orders, first row {res['scenario_first_row']}, "
             f"{res['scenario_ambiguous_share']:.1%} of rows have a day of 12 or less (day != month)")
    for lay, rows in res["scenario"].items():
        L.append(f"  {lay}")
        for name, r in rows.items():
            if r["refused"]:
                L.append(f"      {name:<26} WHOLE LOAD REFUSED  ({r['why']})")
            else:
                L.append(f"      {name:<26} right {r['right']:>5,}  wrong {r['wrong']:>5,}  empty {r['empty']:>5,}  "
                         f"revenue in the wrong month {r['wrong_month_share']:.1%}")
    L.append("")
    L.append(f"3) 30 SEEDS (1-30): ambiguous rows {res['seed_ambiguous_share'][0]:.1%}-{res['seed_ambiguous_share'][1]:.1%}; "
             f"first row ambiguous in {res['seed_first_row_ambiguous']} of 30")
    for lay, rows in res["seeds"].items():
        L.append(f"  {lay}")
        for name, runs in rows.items():
            ok = [r for r in runs if not r["refused"]]
            ref = len(runs) - len(ok)
            if not ok:
                L.append(f"      {name:<26} refused 30 of 30")
                continue
            L.append(f"      {name:<26} refused {ref:>2} of 30; when loaded: right {rng_([r['right'] for r in ok])}, "
                     f"wrong {rng_([r['wrong'] for r in ok])}, empty {rng_([r['empty'] for r in ok])}, wrong-month "
                     f"revenue {min(r['wrong_month_share'] for r in ok):.1%}-{max(r['wrong_month_share'] for r in ok):.1%}")
        if lay.startswith("UK"):
            pr = [r["refused"] for r in rows.get("pandas", [])]
            fa = [r["first_ambiguous"] for r in rows.get("pandas", [])]
            if pr:
                L.append(f"      pandas refused exactly when the first row was ambiguous: {pr == fa}")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    import warnings

    warnings.simplefilter("ignore")
    res = run()
    txt = write(res)
    open("evidence.txt", "w").write(txt)
    json.dump(res, open("results.json", "w"), indent=1, default=str)
    print(txt)
