"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded, fictional.

Sections 1-5 are counts and the model on top of them, so they reproduce to the character. Section 6 is local wall
time, which does not - it is reported, never asserted."""

from __future__ import annotations

import json
import platform
from typing import Any, Dict, List, Tuple

import explore as E

SMALL, BIG = "4,096 files", "8 files"
FULL = "SUM(amount) (one column)"


def grid_key(r: Dict[str, Any]) -> str:
    """The full-scan read pattern per layout and reader. Filtered queries are left out on purpose: which files the
    hour or the customer falls in depends on the data, so their call counts move by a few per seed."""
    return json.dumps({lay: {rd: [m["files"], m["calls"]] for rd, m in L["q"][FULL].items()}
                       for lay, L in r["layouts"].items()}, sort_keys=True)


def seeds(n: int = 10) -> Dict[str, Any]:
    keys, wrong, hour_ratio = set(), 0, []
    for s in range(1, n + 1):
        r = E.run(s, timing=False)
        keys.add(grid_key(r))
        wrong += sum(not m["ok"] for L in r["layouts"].values() for q in L["q"].values() for m in q.values())
        h = {k: r["layouts"][k]["q"]["one hour by event_ts"]["duckdb"]["bytes"] for k in (SMALL, BIG)}
        hour_ratio.append(h[SMALL] / h[BIG])
    return {"n": n, "distinct_grids": len(keys), "wrong_answers": wrong,
            "hour_ratio_min": round(min(hour_ratio), 1), "hour_ratio_max": round(max(hour_ratio), 1)}


def build(n_seeds: int = 10) -> Tuple[str, Dict[str, Any]]:
    r = E.run(230)
    lay = r["layouts"]
    a = E.ASSUMPTIONS
    L: List[str] = ["small-files-problem evidence (seed 230, fictional events)", ""]
    L.append(f"table: {E.ROWS:,} events, one day, written in arrival order as 1 to 4,096 Parquet files; "
             f"rows wanted: one hour {r['want']['one hour by event_ts']:,}, customer 1234 {r['want']['customer_id = 1234']}")
    L.append("")
    L.append("1. Counted reads (duckdb | pyarrow): files opened, read calls, MB read; every answer checked")
    L.append(f"{'layout':22s}{'query':28s}{'duckdb':>28s}{'pyarrow':>28s}")
    for ln, v in lay.items():
        for q, m in v["q"].items():
            cells = "".join(f"{m[rd]['files']:>6}f {m[rd]['calls']:>6}c {m[rd]['bytes'] / 1e6:>7.2f}MB "
                            f"{'ok' if m[rd]['ok'] else 'WRONG':>5}" for rd in E.READERS)
            L.append(f"{ln:22s}{q:28s}{cells}")
    L.append("")
    L.append("2. Read calls per file and bytes on disk")
    for ln, v in lay.items():
        c = v["q"][FULL]["duckdb"]["calls"]
        L.append(f"{ln:22s} {v['bytes_on_disk'] / 1e6:6.2f} MB on disk ({v['bytes_on_disk'] / lay['8 files']['bytes_on_disk']:.2f}x "
                 f"of 8 files), {c / v['files']:.2f} duckdb read calls per file for {FULL}")
    L.append("")
    L.append(f"3. Remote model (assumed: ${a['get_usd_per_1k']}/1k GET, {a['first_byte_ms']:g} ms first byte, "
             f"{a['parallel_requests']} in flight, {a['throughput_mb_s']:g} MB/s), duckdb, {FULL}")
    for ln, v in lay.items():
        m = v["q"][FULL]["duckdb"]
        L.append(f"{ln:22s} ${m['remote']['usd']:.6f} per query, {m['remote']['secs']:.3f} s per query, "
                 f"${m['remote']['usd'] * a['queries_per_day'] * 365:,.2f} a year at {a['queries_per_day']:,} queries a day")
    per_file_calls = lay[SMALL]["q"][FULL]["duckdb"]["calls"] / lay[SMALL]["files"]
    two_m = E.remote_model(int(2_000_000 * per_file_calls), 0, 2_000_000)
    L.append(f"extrapolated to 2,000,000 files at the measured {per_file_calls:.2f} calls per file: "
             f"${two_m['usd']:.2f} and {two_m['secs'] / 3600:.1f} h per full query before a byte of data is streamed")
    L.append("")
    sm, bg = lay[SMALL]["q"][FULL]["duckdb"], lay[BIG]["q"][FULL]["duckdb"]
    be = E.break_even(sm["remote"], bg["remote"], lay[SMALL]["files"], sm["calls"], 8)
    L.append(f"4. Compaction break-even ({SMALL} -> {BIG})")
    L.append(f"compaction requests: ${be['compaction_usd']:.6f}; saves ${be['saved_per_query_usd']:.6f} and "
             f"{be['saved_secs_per_query']} s per full query; pays back after {be['queries']} queries")
    L.append(f"compaction reads every file once ({sm['calls']} calls), the same calls as one full query ({sm['calls']})")
    L.append("")
    one, eight = lay["1 file, 1 row group"]["q"], lay["1 file, 8 row groups"]["q"]
    L.append("5. Over-compaction: one file, one row group vs eight row groups (duckdb MB read)")
    for q in E.QUERIES:
        b1, b8 = one[q]["duckdb"]["bytes"], eight[q]["duckdb"]["bytes"]
        L.append(f"{q:28s} {b1 / 1e6:7.2f} MB vs {b8 / 1e6:7.2f} MB ({b1 / b8:.1f}x)")
    hb = lay[BIG]["q"]["one hour by event_ts"]["duckdb"]["bytes"]
    hs = lay[SMALL]["q"]["one hour by event_ts"]["duckdb"]["bytes"]
    L.append(f"one hour by event_ts: 8 files {hb / 1e6:.2f} MB, 4,096 files {hs / 1e6:.2f} MB, "
             f"1 file 1 row group {one['one hour by event_ts']['duckdb']['bytes'] / 1e6:.2f} MB")
    sd = seeds(n_seeds)
    L.append(f"{sd['n']} seeds: distinct full-scan files-and-calls grids {sd['distinct_grids']}, wrong answers "
             f"{sd['wrong_answers']}, one hour by event_ts 4,096 vs 8 files {sd['hour_ratio_min']}-{sd['hour_ratio_max']}x the bytes")
    L.append("")
    L.append("6. Local wall time, median of 5, SSD (not reproducible to the character; never asserted)")
    for ln, v in lay.items():
        L.append(f"{ln:22s}" + "  ".join(f"{q.split(' ')[0]} duckdb {v['q'][q]['duckdb']['wall_s'] * 1000:6.1f} ms "
                                        f"pyarrow {v['q'][q]['pyarrow']['wall_s'] * 1000:6.1f} ms" for q in E.QUERIES))
    L.append(f"compaction {SMALL} -> {BIG}: {r['compact_to_8']['secs']} s")
    L.append("")
    import duckdb
    import pyarrow as pa
    L.append(f"python {platform.python_version()}, duckdb {duckdb.__version__}, pyarrow {pa.__version__}")
    payload = {"layouts": lay, "want": r["want"], "break_even": be, "two_million": two_m,
               "per_file_calls": per_file_calls, "seeds": sd, "compact_to_8": r["compact_to_8"],
               "assumptions": a}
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
