"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import explore as E


def cell(m: Any) -> str:
    if m is None:
        return "-"
    if m["verdict"] == "REFUSED":
        return "REFUSED"
    return f"{m['verdict']} {m['files']}f {m['pct_of_full']}%"


def tally(r: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    out = {rd: {"PRUNED": 0, "SCANNED": 0, "WRONG": 0, "REFUSED": 0, "n/a": 0} for rd in E.READERS}
    for v in r["queries"].values():
        for rd in E.READERS:
            out[rd]["n/a" if v[rd] is None else v[rd]["verdict"]] += 1
    return out


def pairs(r: Dict[str, Any]) -> List[Tuple[str, str, str, str, float]]:
    """Same rows, different cost: (label, reader, query a, query b, bytes ratio b/a)."""
    q = r["queries"]
    spec = [("timestamp filter vs the same plus dt", "duckdb", "event_ts within the day AND dt = ...",
             "event_ts within the day (no dt)"),
            ("timestamp filter vs the same plus dt", "pyarrow", "event_ts within the day AND dt = ...",
             "event_ts within the day (no dt)"),
            ("join on dt: typed DATE vs left as text", "duckdb", "JOIN promo_days ON dt", "JOIN promo_days ON dt"),
            ("scalar subquery: typed DATE vs left as text", "duckdb", "dt = (SELECT max(d) FROM promo_days)",
             "dt = (SELECT max(d) FROM promo_days)")]
    out = []
    for label, rd, a, b in spec:
        rb = "duckdb-text" if "text" in label else rd
        out.append((label, rd, q[a][rd]["files"], q[b][rb]["files"], round(q[b][rb]["bytes"] / q[a][rd]["bytes"], 1)))
    return out


def grid_key(r: Dict[str, Any]) -> str:
    return json.dumps({k: {rd: (None if v[rd] is None else [v[rd]["verdict"], v[rd]["files"]]) for rd in E.READERS}
                       for k, v in r["queries"].items()}, sort_keys=True)


def seeds(n: int = 30) -> Dict[str, Any]:
    keys, ts_pct = set(), []
    for s in range(1, n + 1):
        r = E.run(s)
        keys.add(grid_key(r))
        ts_pct.append(r["queries"]["event_ts within the day (no dt)"]["duckdb"]["pct_of_full"])
    return {"n": n, "distinct_grids": len(keys), "duckdb_ts_pct_min": min(ts_pct), "duckdb_ts_pct_max": max(ts_pct)}


def build(n_seeds: int = 30) -> Tuple[str, Dict[str, Any]]:
    r = E.run(229)
    q = r["queries"]
    t = tally(r)
    p = pairs(r)
    sd = seeds(n_seeds)
    wrong = [(k, rd, v[rd]["rows"], v["want_rows"]) for k, v in q.items() for rd in E.READERS
             if v[rd] is not None and v[rd]["verdict"] == "WRONG"]
    refused = [(k, rd, v[rd]["error"]) for k, v in q.items() for rd in E.READERS
               if v[rd] is not None and v[rd]["verdict"] == "REFUSED"]
    L: List[str] = ["partition-pruning evidence (seed 229, fictional events)", ""]
    L.append(f"table: {E.DAYS} days x {len(E.REGIONS)} regions = {r['total_files']} files, {E.ROWS} rows each, "
             f"row groups of {E.ROW_GROUP}; full scan bytes {r['full_scan_bytes']}")
    L.append("")
    L.append("1. Every query, every reader (verdict, files opened, bytes as % of that reader's full scan)")
    L.append(f"{'query':42s}{'want':>7}{'need':>5}  " + "".join(f"{rd:24s}" for rd in E.READERS))
    for k, v in q.items():
        L.append(f"{k:42s}{v['want_rows']:>7}{v['need_files']:>5}  " + "".join(f"{cell(v[rd]):24s}" for rd in E.READERS))
    L.append("")
    L.append("2. Same rows, different cost")
    for label, rd, fa, fb, ratio in p:
        L.append(f"{label} ({rd}): {fa} files -> {fb} files, {ratio}x the bytes")
    L.append("")
    L.append("3. No error, wrong rows")
    for k, rd, got, want in wrong:
        L.append(f"{k} | {rd}: {got} rows, want {want}")
    L.append("")
    L.append("4. Per reader")
    for rd in E.READERS:
        L.append(f"{rd}: " + ", ".join(f"{k} {n}" for k, n in t[rd].items()))
    L.append("")
    L.append("5. Over seeds")
    L.append(f"{sd['n']} seeds, distinct verdict-and-file-count grids: {sd['distinct_grids']}")
    L.append(f"duckdb timestamp filter without dt reads {sd['duckdb_ts_pct_min']}-{sd['duckdb_ts_pct_max']}% of a full scan")
    L.append("")
    L.append("Refusals")
    for k, rd, err in refused:
        L.append(f"{k} | {rd}: {err}")
    L.append("")
    import duckdb
    import pandas as pd
    import pyarrow as pa
    L.append(f"python {platform.python_version()}, duckdb {duckdb.__version__}, pyarrow {pa.__version__}, "
             f"pandas {pd.__version__}")
    payload = {"grid": q, "tally": t, "pairs": p, "wrong": wrong, "seeds": sd,
               "total_files": r["total_files"], "full_scan_bytes": r["full_scan_bytes"]}
    return "\n".join(L) + "\n", payload


if __name__ == "__main__":
    import os
    import sys

    txt, payload = build()
    open("evidence.txt", "w").write(txt)
    json.dump(payload, open("results.json", "w"), indent=1, default=str)
    print(txt)
    sys.stdout.flush()
    os._exit(0)  # DuckDB holding a Python filesystem can hang interpreter shutdown
