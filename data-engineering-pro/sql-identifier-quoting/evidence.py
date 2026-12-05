"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List

import explore as E
import numpy as np


def versions(engs: List[E.Engine]) -> str:
    import sqlite3

    import duckdb
    import sqlglot

    pgs = [e for e in engs if e.name == "PostgreSQL"]
    pg = pgs[0].run("SHOW server_version")[0][0] if pgs else "absent"
    my = [getattr(e, "version", "") for e in engs if e.name.startswith("MySQL")]
    return (f"PostgreSQL {pg}, MySQL {my[0] if my else 'absent'}, SQLite {sqlite3.sqlite_version}, "
            f"DuckDB {duckdb.__version__}, sqlglot {sqlglot.__version__}, Python {platform.python_version()}, "
            f"{platform.system()}")


def run() -> Dict[str, Any]:
    engs = E.start_engines()
    try:
        ver = versions(engs)
        fixed = {e.name: E.fixed_probe(e) for e in engs}
        model = {d: E.sqlglot_stored(v) for d, v in E.SQLGLOT_DIALECTS.items()}
        wh = E.make_warehouse(np.random.default_rng(220))
        scored = {e.name: E.score(e, wh) for e in engs}
        meta = {"tables": len(wh), "cols": sum(len(t["cols"]) for t in wh),
                "twin_tables": sum(any(c[2] == "case twin" for c in t["cols"]) for t in wh),
                "by_style": {st: sum(c[2] == st for t in wh for c in t["cols"]) for st in E.STYLES}}
        seeds: Dict[str, Dict[str, Dict[str, List[int]]]] = {e.name: {} for e in engs}
        for s in range(1, 31):
            w = E.make_warehouse(np.random.default_rng(s))
            for e in engs:
                r = E.score(e, w)
                d = seeds[e.name]
                d.setdefault("ddl_refused", {"n": []})["n"].append(r["ddl_refused"])
                for q, v in r["queries"].items():
                    for k in ("wrong", "error"):
                        d.setdefault(q, {"wrong": [], "error": []})[k].append(v[k])
    finally:
        for e in engs:
            e.close()
    return {"versions": ver, "fixed": fixed, "model": model, "scored": scored, "meta": meta, "seeds": seeds}


def lines(r: Dict[str, Any]) -> List[str]:
    fx, sc, m = r["fixed"], r["scored"], r["meta"]
    engs = list(fx)
    out = [f"sql-identifier-quoting evidence: {len(engs)} real engines, one DDL; then a {m['tables']}-table warehouse "
           f"({m['cols']:,} columns, Generator(220)) referenced 3 ways, and 30 seeds. Every value fictional.",
           f"   ran on: {r['versions']}", ""]

    out.append("1. One declaration, what each engine stores, and which references work (ok / x)")
    for label in E.DECLS:
        out.append(f"   {label}")
        out.append(f"     {'engine':<14}{'column':<10}{'table':<8}" + "".join(f"{x:>11}" for x in E.REFS)
                   + "   header for orderid")
        for e in engs:
            d = fx[e]["decls"][label]
            out.append(f"     {e:<14}{d['stored']:<10}{d['stored_table']:<8}"
                       + "".join(f"{'ok' if d['column_refs'][x] == 'ok' else 'x':>11}" for x in E.REFS)
                       + f"   {d['headers'].get('orderid', '(error)')}")
        out.append("     table refs orders / Orders / ORDERS / \"orders\" / \"Orders\": "
                   + "; ".join(f"{e} " + "".join("+" if fx[e]["decls"][label]["table_refs"][t] == "ok" else "-"
                                                for t in fx[e]["decls"][label]["table_refs"]) for e in engs))
    out.append("")

    out.append("2. DDL each engine refuses (MySQL gets backticks for every double quote)")
    for label in E.DDL_PROBES:
        out.append(f"   {label:<34}" + "; ".join(f"{e}: {fx[e]['ddl'][label]}" for e in engs))
    out.append("   SELECT user FROM a table with a quoted \"user\" column: "
               + "; ".join(f"{e}: {fx[e]['select_user_unquoted']}" for e in engs))
    out.append("   SELECT ID FROM a table with \"id\" = 1 and \"ID\" = 2: "
               + "; ".join(f"{e}: {fx[e].get('twin_unquoted_ID', 'table refused')}" for e in engs))
    out.append("")

    out.append("3. sqlglot's normalised name vs the column name the engine returns for SELECT *")
    for d, v in r["model"].items():
        real = {lab: fx[d]["decls"][lab]["stored"] for lab in E.DECLS} if d in fx else None
        out.append(f"   {d:<24}" + "; ".join(f"{lab}: {v[lab]}" + ("" if real is None else
                   (" (same)" if v[lab] == real[lab] else f" (engine returns {real[lab]})")) for lab in E.DECLS))
    out.append("")

    out.append(f"4. {m['tables']} tables, {m['cols']:,} columns ("
               + ", ".join(f"{k} {v}" for k, v in m["by_style"].items())
               + f"); {m['twin_tables']} tables hold a case twin. ok = got its own value; wrong = another value, no error")
    out.append(f"   {'engine':<14}{'tables refused':>15}  " + "".join(f"{q:<36}" for q in E.QUERY_STYLES))
    for e in engs:
        s = sc[e]
        cells = []
        for q in E.QUERY_STYLES:
            v = s["queries"][q]
            cells.append(f"ok {v['ok']:>4} wrong {v['wrong']:>3} err {v['error']:>3} hdr {v['header_is_declared']:>4}")
        out.append(f"   {e:<14}{s['ddl_refused']:>15}  " + "".join(f"{c:<36}" for c in cells))
    for e in engs:
        for q in E.QUERY_STYLES:
            v = sc[e]["queries"][q]
            if v["wrong"] or v["error"]:
                out.append(f"   {e}, {q}: wrong {v['wrong_by_style']}, error {v['error_by_style']}")
    out.append("   hdr = result column header equals the declared spelling (what a DataFrame built from it is keyed by)")
    out.append("")

    out.append("5. Over 30 seeded warehouses: tables refused, and references wrong / refused (min-max)")
    for e, d in r["seeds"].items():
        out.append(f"   {e:<14} refused {min(d['ddl_refused']['n']):>3}-{max(d['ddl_refused']['n']):<4}"
                   + "".join(f"  {q}: wrong {min(d[q]['wrong'])}-{max(d[q]['wrong'])}, "
                             f"err {min(d[q]['error'])}-{max(d[q]['error'])}" for q in E.QUERY_STYLES))
    return out


if __name__ == "__main__":
    import sys

    if "--from-json" in sys.argv:  # re-render the text without restarting five engines
        r = json.load(open("results.json"))
    else:
        r = run()
        json.dump(r, open("results.json", "w"), indent=1, ensure_ascii=False, default=str)
    out = lines(r)
    open("evidence.txt", "w").write("\n".join(out) + "\n")

