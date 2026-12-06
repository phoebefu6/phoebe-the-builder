"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E
import numpy as np

SILENT = ("wrap", "saturate", "invented", "float", "null")


def versions(engs: List[E.Engine]) -> str:
    import sqlite3

    import pandas
    import polars
    import pyarrow

    got = {e.name: e for e in engs}
    pg = got["PostgreSQL"].run("SHOW server_version")[0][0] if "PostgreSQL" in got else "absent"
    my = getattr(got.get("MySQL strict"), "version", "absent")
    node = E.subprocess.run([E.NODE, "--version"], capture_output=True, text=True).stdout.strip() if E.NODE else "absent"
    import duckdb

    return (f"numpy {np.__version__}, pandas {pandas.__version__}, pyarrow {pyarrow.__version__}, polars "
            f"{polars.__version__}, Node {node}, SQLite {sqlite3.sqlite_version}, DuckDB {duckdb.__version__}, "
            f"PostgreSQL {pg}, MySQL {my}, Python {platform.python_version()}, {platform.system()} {platform.machine()}")


def extras(engs: List[E.Engine]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for e in engs:
        if e.name == "MySQL strict":
            out["mysql_strict_cast_minus1_unsigned"] = e.run("SELECT CAST(-1 AS UNSIGNED)")[0][0]
            out["mysql_strict_int_plus_1_type"] = "BIGINT arithmetic"
    r, _ = E.attempt(lambda: E.pyarrow_infer_2_63())
    out["pyarrow_infer_2_63"] = f"{type(r).__name__}: {r}" if isinstance(r, Exception) else str(r)
    return out


def run() -> Dict[str, Any]:
    engs = E.start_engines()
    try:
        ver = versions(engs)
        matrix = {e.name: {lab: E.probe(e, op, ty, v) for lab, op, ty, v in E.PROBES} for e in engs}
        notes = {e.name: e.note for e in engs}
        ex = extras(engs)
        sites, vals = E.make_clicks(np.random.default_rng(221))
        main = {e.name: E.scenario(e, sites, vals) for e in engs}
        seeds: Dict[str, List[Dict[str, Any]]] = {e.name: [] for e in engs}
        for s in range(1, 31):
            st, vl = E.make_clicks(np.random.default_rng(s))
            for e in engs:
                seeds[e.name].append(E.scenario(e, st, vl))
    finally:
        E.stop_engines(engs)
    return {"versions": ver, "notes": notes, "matrix": matrix, "extras": ex, "scenario": main, "seeds": seeds}


def silent(d: Dict[str, int]) -> int:
    return sum(v for k, v in d.items() if k in SILENT)


def lines(r: Dict[str, Any]) -> List[str]:
    mx, sc = r["matrix"], r["scenario"]
    engs = list(mx)
    labs = [p[0] for p in E.PROBES]
    out = [f"int-overflow-cast evidence: {len(labs)} out-of-range integer operations through {len(engs)} real tools; then "
           "a year of fictional page views for 300 sites (Generator(221)), and 30 seeds. Every value fictional.",
           f"   ran on: {r['versions']}", ""]

    out.append("1. Outcome per tool and operation (W = a warning was raised; exact = the true integer came back)")
    out.append(f"   {'tool':<20}" + "".join(f"{lab[:14]:>15}" for lab in labs))
    for e in engs:
        out.append(f"   {e:<20}" + "".join(f"{mx[e][lab]['outcome'] + ('W' if mx[e][lab]['warned'] else ''):>15}"
                                          for lab in labs))
    out.append("   columns: " + "; ".join(f"{i + 1}. {lab}" for i, lab in enumerate(labs)))
    out.append("   tools: " + "; ".join(f"{e} = {r['notes'][e]}" for e in engs))
    out.append("")

    out.append("2. Silent outcomes (wrap, saturate, invented, float, null) per operation, of the tools that have it")
    for lab in labs:
        have = [e for e in engs if mx[e][lab]["outcome"] != "n/a"]
        sil = [e for e in have if mx[e][lab]["outcome"] in SILENT]
        err = [e for e in have if mx[e][lab]["outcome"] == "error"]
        out.append(f"   {lab:<26} silent {len(sil):>2} of {len(have):>2}, error {len(err):>2}, exact "
                   f"{len(have) - len(sil) - len(err):>2}   silent: {', '.join(sil) or '-'}")
    out.append("")

    out.append("3. What came back (value or error), for the tools that did not return the exact integer")
    for lab in labs:
        vals = {}
        for e in engs:
            p = mx[e][lab]
            if p["outcome"] not in ("exact", "n/a"):
                vals.setdefault(f"{p['outcome']} {p['raw']}", []).append(e)
        out.append(f"   {lab}")
        for k, es in vals.items():
            out.append(f"     {k[:110]}  <- {', '.join(es)}")
    ex = r["extras"]
    if "mysql_strict_cast_minus1_unsigned" in ex:
        out.append(f"   MySQL strict mode refuses -1 into INT UNSIGNED, but SELECT CAST(-1 AS UNSIGNED) returns "
                   f"{ex['mysql_strict_cast_minus1_unsigned']}")
    out.append(f"   pyarrow cannot build an array from Python 2**63 at all: {ex['pyarrow_infer_2_63']}")
    out.append("")

    first = next(iter(sc.values()))
    out.append(f"4. A year of daily page views, stored int32 (fits: the largest day is far below 2^31). {first['sites']} "
               f"sites, {first['over']} of them pass 2,147,483,647 for the year. Per tool: the annual total, the running "
               "total, and loading the correct totals into an int32 summary column")
    out.append(f"   {'tool':<20}{'annual total':<24}{'running total':<62}{'load into int32 column'}")
    for e in engs:
        s = sc[e]
        ru = s["running"]
        rtxt = (f"wrong {ru['wrong']}, negative {ru['went_negative']}, error {ru['error']}"
                + (f", median first wrong day {ru['first_wrong_day']}" if ru.get("first_wrong_day") else "")
                if "wrong" in ru else ", ".join(f"{k} {v}" for k, v in ru.items()))
        out.append(f"   {e:<20}{', '.join(f'{k} {v}' for k, v in s['total'].items()):<24}{rtxt:<62}"
                   + ", ".join(f"{k} {v}" for k, v in s["load"].items()))
    out.append("")

    out.append("5. Over 30 seeded years: sites over the limit, and per tool the sites given a wrong number with no error "
               "(total / running / load) and sites refused (load) - min-max")
    ov = [d["over"] for d in next(iter(r["seeds"].values()))]
    out.append(f"   sites over 2^31 for the year: {min(ov)}-{max(ov)} of 300")
    for e, ds in r["seeds"].items():
        def rng(xs: List[int], na: bool) -> str:
            return "n/a" if na else f"{min(xs)}-{max(xs)}"

        tw = rng([silent(d["total"]) for d in ds], "n/a" in ds[0]["total"])
        rw = rng([d["running"].get("wrong", 0) for d in ds], "n/a" in ds[0]["running"])
        lw = rng([silent(d["load"]) for d in ds], False)
        le = rng([sum(v for k, v in d["load"].items() if k.startswith("error")) for d in ds], False)
        out.append(f"   {e:<20} total wrong {tw:<9} running wrong {rw:<9} load wrong {lw:<9} load refused {le}")
    return out


if __name__ == "__main__":
    import sys

    if "--from-json" in sys.argv:  # re-render the text without restarting the servers
        r = json.load(open("results.json"))
    else:
        r = run()
        json.dump(r, open("results.json", "w"), indent=1, ensure_ascii=False, default=str)
    out = lines(r)
    open("evidence.txt", "w").write("\n".join(out) + "\n")
    print("\n".join(out))
