"""One query scanned four terabytes: six pre-flight guards judge 21 queries BEFORE they run, then every query runs
through a filesystem that counts the bytes it really reads.

Bytes are measured (DuckDB over partitioned Parquet). Money is a MODEL: the fictional table is scaled up to 4 TB and
billed per TB read, with every input in ASSUMPTIONS. Seeded (Generator(231)), every value fictional.
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import sqlglot
from fsspec.implementations.local import LocalFileSystem
from sqlglot import exp

DAYS, CUSTOMERS = 60, 20_000
START = dt.date(2026, 1, 1)
COLUMNS = ("event_id", "customer_id", "event_ts", "amount", "status", "payload", "dt")
UNIQUE = {"events": {"event_id"}, "customers": {"customer_id"}, "promo_days": {"dt"}}  # declared keys
TAIL_READ = 16_384  # DuckDB fetches at least this much from the end of every file to get its footer (measured)
ASSUMPTIONS = {
    "table_tb": 4.0,         # the events table is scaled to this size, so 100% of it read = this many TB billed
    "usd_per_tb": 5.0,       # Athena list price per TB scanned
    "budget_usd": 2.0,       # a query expected to cost more than this is refused
    "explode_ratio": 10.0,   # peak rows inside the query / rows scanned: above this it is a runaway join
}
E_ = "events"
QUERIES: Dict[str, str] = {
    "full export": f"SELECT * FROM {E_}",
    "peek, LIMIT 10": f"SELECT * FROM {E_} LIMIT 10",
    "top 10 by amount": f"SELECT * FROM {E_} ORDER BY amount DESC LIMIT 10",
    "top 10 payloads": f"SELECT payload FROM {E_} ORDER BY payload LIMIT 10",
    "total revenue": f"SELECT sum(amount) FROM {E_}",
    "row count": f"SELECT count(*) FROM {E_}",
    "one day, all columns": f"SELECT * FROM {E_} WHERE dt = DATE '2026-02-10'",
    "one day, revenue": f"SELECT sum(amount) FROM {E_} WHERE dt = DATE '2026-02-10'",
    "last 7 days by status": f"SELECT status, sum(amount) FROM {E_} WHERE dt >= DATE '2026-02-23' GROUP BY status",
    "dt filter that keeps it all": f"SELECT event_id, payload FROM {E_} WHERE dt >= DATE '2026-01-01'",
    "AND/OR without brackets": f"SELECT event_id, payload FROM {E_} WHERE dt = DATE '2026-02-10' "
                               "AND status = 'fail' OR amount > 900",
    "one day by event_ts, no dt": f"SELECT * FROM {E_} WHERE event_ts >= TIMESTAMP '2026-02-10' "
                                  "AND event_ts < TIMESTAMP '2026-02-11'",
    "one customer, all history": f"SELECT * FROM {E_} WHERE customer_id = 1234",
    "text search": f"SELECT count(*) FROM {E_} WHERE payload LIKE '%dead%'",
    "SELECT * in a CTE": f"WITH e AS (SELECT * FROM {E_}) SELECT status, avg(amount) FROM e GROUP BY status",
    "promo days via join": f"SELECT e.payload FROM {E_} e JOIN promo_days p ON e.dt = p.dt",
    "revenue by segment": f"SELECT c.segment, sum(e.amount) FROM {E_} e JOIN customers c "
                          "ON e.customer_id = c.customer_id GROUP BY c.segment",
    "payload self-union x3": " UNION ALL ".join(f"SELECT max(payload) FROM {E_} WHERE status = '{s}'"
                                                for s in ("ok", "retry", "fail")),
    "self-join on customer": f"SELECT count(*) FROM {E_} a JOIN {E_} b ON a.customer_id = b.customer_id",
    "same-day repeat buyers": f"SELECT count(*) FROM {E_} a JOIN {E_} b ON a.customer_id = b.customer_id "
                              "AND a.dt = b.dt WHERE a.dt = DATE '2026-02-10'",
    "one-day cross join": f"SELECT sum(a.amount * b.amount) FROM {E_} a, {E_} b "
                          "WHERE a.dt = DATE '2026-01-03' AND b.dt = DATE '2026-01-03'",
}
GUARDS = ("no SELECT *", "must filter dt", "must aggregate or LIMIT", "table size", "EXPLAIN rows x width",
          "plan + footers", "plan + footers + keys")

STATS: Dict[str, int] = {"bytes": 0}


class _Counted:
    """Wraps an open file; every byte read is added to STATS."""

    def __init__(self, f: Any) -> None:
        self._f = f

    def read(self, n: int = -1) -> bytes:
        b = self._f.read(n)
        STATS["bytes"] += len(b)
        return b

    def readinto(self, buf: Any) -> int:
        n = self._f.readinto(buf)
        STATS["bytes"] += n or 0
        return n

    def __getattr__(self, k: str) -> Any:
        return getattr(self._f, k)


class CountingFS(LocalFileSystem):
    """Local disk under count://. unstrip_protocol must keep the prefix, or DuckDB re-opens globbed paths natively
    and nothing is counted (found in Day 229)."""

    protocol = "count"

    @classmethod
    def _strip_protocol(cls, path: Any) -> str:
        path = str(path)
        return LocalFileSystem._strip_protocol(path[8:] if path.startswith("count://") else path)

    def unstrip_protocol(self, name: str) -> str:
        return "count://" + self._strip_protocol(name)

    def _open(self, path: str, mode: str = "rb", **kw: Any) -> Any:
        f = super()._open(path, mode, **kw)
        return _Counted(f) if "r" in mode else f


def write_tables(root: str, seed: int = 231) -> None:
    """60 daily partitions that grow from ~4,000 to ~16,000 rows; payload is most of the bytes, as it usually is."""
    rng = np.random.default_rng(seed)
    first = 0
    for d in range(DAYS):
        n = int(rng.integers(3_800, 4_200) * (1 + 3 * d / (DAYS - 1)))
        day = START + dt.timedelta(days=d)
        secs = np.sort(rng.integers(0, 86_400_000_000, n)).astype("timedelta64[us]")
        raw = rng.bytes(60 * n).hex()
        t = pa.table({"event_id": np.arange(first, first + n), "customer_id": rng.integers(1, CUSTOMERS + 1, n),
                      "event_ts": pa.array(np.datetime64(day, "us") + secs, pa.timestamp("us")),
                      "amount": np.round(rng.gamma(2.0, 40.0, n), 2),
                      "status": pa.array(rng.choice(["ok", "retry", "fail"], n, p=[0.9, 0.08, 0.02])),
                      "payload": [raw[i * 120:(i + 1) * 120] for i in range(n)]})
        first += n
        p = os.path.join(root, "events", f"dt={day}")
        os.makedirs(p)
        pq.write_table(t, os.path.join(p, "part-0.parquet"))
    os.makedirs(os.path.join(root, "customers"))
    pq.write_table(pa.table({"customer_id": np.arange(1, CUSTOMERS + 1),
                             "segment": pa.array(rng.choice(["new", "core", "vip"], CUSTOMERS))}),
                   os.path.join(root, "customers", "part-0.parquet"))


def connect(root: str, fs: Optional[CountingFS] = None) -> Any:
    """One thread, so a LIMIT stops at the same place every run."""
    con = duckdb.connect()
    con.execute("SET threads = 1")
    con.execute("SET enable_external_file_cache = false")
    pre = ""
    if fs is not None:
        con.register_filesystem(fs)
        pre = "count://"
    con.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{pre}{root}/events/*/*.parquet', "
                "hive_partitioning = true)")
    con.execute(f"CREATE VIEW customers AS SELECT * FROM read_parquet('{pre}{root}/customers/*.parquet')")
    con.execute("CREATE TABLE promo_days AS SELECT unnest([DATE '2026-01-15', DATE '2026-02-14']) AS dt")
    return con


# ---- what a guard may look at before the query runs: the SQL text, the plan, and the Parquet footers ----

def footers(root: str) -> Dict[str, Any]:
    """Per partition: compressed bytes of each column chunk, footer bytes, rows. Metadata only, no data pages."""
    parts: List[Dict[str, Any]] = []
    for f in sorted(glob.glob(f"{root}/events/*/*.parquet")):
        m = pq.read_metadata(f)
        cols = {c: 0 for c in COLUMNS}
        for g in range(m.num_row_groups):
            for i in range(m.num_columns):
                c = m.row_group(g).column(i)
                cols[c.path_in_schema] += c.total_compressed_size
        parts.append({"dt": f.split("dt=")[1][:10], "cols": cols, "footer": max(m.serialized_size + 8, TAIL_READ), "rows": m.num_rows,
                      "file": os.path.getsize(f)})
    return {"parts": parts, "rows": sum(p["rows"] for p in parts), "file": sum(p["file"] for p in parts),
            "customers": sum(os.path.getsize(f) for f in glob.glob(f"{root}/customers/*.parquet"))}


def plan(con: Any, sql: str) -> List[Dict[str, Any]]:
    """Flat list of operators from EXPLAIN (FORMAT JSON). Planning reads footers, never data pages."""
    todo = json.loads(con.execute("EXPLAIN (FORMAT JSON) " + sql).fetchall()[0][1])
    out = []
    while todo:
        n = todo.pop()
        out.append({"name": n["name"].strip(), **n["extra_info"]})
        todo += n["children"]
    return out


def _as_text(v: Any) -> str:
    return " AND ".join(v) if isinstance(v, list) else str(v or "")


def plan_bytes(con: Any, ops: List[Dict[str, Any]], foot: Dict[str, Any]) -> int:
    """For every scan in the plan: the column chunks it names (projected or filtered), in the partitions its File
    Filters keep, plus those footers. An upper bound: LIMIT, min/max skipping and join filters act at run time."""
    total = 0
    for op in ops:
        if op["name"] != "READ_PARQUET":
            continue
        words = set(re.findall(r"\w+", _as_text(op.get("Projections")) + " " + _as_text(op.get("Filters"))))
        if "segment" in words:
            total += foot["customers"]
            continue
        keep = _as_text(op.get("File Filters")) or "true"
        kept = {r[0] for r in con.execute(
            f"SELECT dt::VARCHAR FROM (SELECT unnest(?)::DATE AS dt) WHERE {keep}",
            [[p["dt"] for p in foot["parts"]]]).fetchall()}
        total += sum(p["footer"] + sum(b for c, b in p["cols"].items() if c in words)
                     for p in foot["parts"] if p["dt"] in kept)
    return total


def unkeyed_join(sql: str) -> bool:
    """True if any join has no side joined on a declared unique key - the shape that can multiply rows."""
    for sel in sqlglot.parse_one(sql, read="duckdb").find_all(exp.Select):
        joins = sel.args.get("joins") or []
        names = {t.alias_or_name: t.name for t in sel.find_all(exp.Table)}
        where = sel.args.get("where")
        for j in joins:
            keyed = any(i.name in UNIQUE.get(n, set()) for i in j.args.get("using") or [] for n in names.values())
            for src in (j.args.get("on"), where):
                for eq in src.find_all(exp.EQ) if src else []:
                    if eq.find_ancestor(exp.Or) or not all(isinstance(x, exp.Column) for x in (eq.left, eq.right)):
                        continue
                    keyed |= eq.left.table != eq.right.table and any(
                        c.name in UNIQUE.get(names.get(c.table, ""), set()) for c in (eq.left, eq.right))
            if not keyed:
                return True
    return False


def usd(nbytes: float, foot: Dict[str, Any], a: Dict[str, float] = ASSUMPTIONS) -> float:
    return nbytes / foot["file"] * a["table_tb"] * a["usd_per_tb"]


def judge(con: Any, sql: str, foot: Dict[str, Any], a: Dict[str, float] = ASSUMPTIONS) -> Dict[str, Any]:
    """Each guard's estimate (USD, where it has one) and its verdict, before the query runs."""
    tree = sqlglot.parse_one(sql, read="duckdb")
    ops = plan(con, sql)
    scans = [o for o in ops if o["name"] == "READ_PARQUET"]
    est = {
        "table size": usd(foot["file"] * sum(t.name == "events" for t in tree.find_all(exp.Table)), foot, a),
        "EXPLAIN rows x width": usd(sum(int(o["Estimated Cardinality"]) for o in scans) * foot["file"] / foot["rows"],
                                    foot, a),
        "plan + footers": usd(plan_bytes(con, ops, foot), foot, a),
    }
    star = any(isinstance(e, exp.Star) for s in tree.find_all(exp.Select) for e in s.expressions)
    in_where = {c.name for w in tree.find_all(exp.Where) for c in w.find_all(exp.Column)}
    last = tree if isinstance(tree, exp.Select) else tree.find(exp.Select)
    refuse = {
        "no SELECT *": star,
        "must filter dt": "dt" not in in_where,
        "must aggregate or LIMIT": not (last.args.get("limit") or last.args.get("group")
                                        or any(e.find(exp.AggFunc) for e in last.expressions)),
        **{g: v > a["budget_usd"] for g, v in est.items()},
    }
    refuse["plan + footers + keys"] = refuse["plan + footers"] or unkeyed_join(sql)
    rows = max([int(o["Estimated Cardinality"]) for o in ops if "Estimated Cardinality" in o] or [0])
    return {"est": est, "refuse": refuse, "plan_peak_rows": rows}


# ---- the truth: run it and count ----

def measure(root: str, sql: str) -> Dict[str, int]:
    """Bytes really read (counting filesystem) and the most rows any operator produced (DuckDB's own profiler)."""
    con = connect(root, CountingFS())
    STATS["bytes"] = 0
    con.execute(sql).fetchall()
    n = STATS["bytes"]
    con.close()
    con = connect(root)
    prof = json.loads(con.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql).fetchall()[0][1])
    con.close()
    todo, peak, scanned = [prof], 0, 0
    while todo:
        o = todo.pop()
        rows = int(o.get("operator_cardinality", 0))
        peak = max(peak, rows)
        if "PARQUET" in str(o.get("operator_name", "")):
            scanned += rows
        todo += o.get("children", [])
    return {"bytes": n, "peak_rows": peak, "scan_rows": scanned}


def run(seed: int = 231, names: Optional[List[str]] = None, a: Dict[str, float] = ASSUMPTIONS) -> Dict[str, Any]:
    root = tempfile.mkdtemp(prefix="qcg231_")
    try:
        write_tables(root, seed)
        foot = footers(root)
        con = connect(root)
        out: Dict[str, Any] = {}
        for name in names or list(QUERIES):
            j = judge(con, QUERIES[name], foot, a)
            m = measure(root, QUERIES[name])
            cost = usd(m["bytes"], foot, a)
            ratio = m["peak_rows"] / max(m["scan_rows"], 1)
            out[name] = {**j, **m, "usd": cost, "ratio": ratio, "over": cost > a["budget_usd"],
                         "explodes": ratio > a["explode_ratio"]}
        con.close()
        return {"seed": seed, "q": out, "rows": foot["rows"], "file_bytes": foot["file"],
                "payload_share": sum(p["cols"]["payload"] for p in foot["parts"]) / foot["file"]}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def score(q: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Per guard: expensive queries it let through, runaway joins it let through, harmless queries it refused."""
    out = {}
    for g in GUARDS:
        out[g] = {"missed_over": [n for n, r in q.items() if r["over"] and not r["refuse"][g]],
                  "missed_explode": [n for n, r in q.items() if r["explodes"] and not r["refuse"][g]],
                  "refused_ok": [n for n, r in q.items() if r["refuse"][g] and not r["over"] and not r["explodes"]]}
        out[g]["let_through_usd"] = sum(q[n]["usd"] for n in out[g]["missed_over"])
    return out


def bound_gaps(q: Dict[str, Any]) -> List[Tuple[str, float]]:
    """Plan estimate / actual, largest first: where the upper bound is loose."""
    return sorted(((n, r["est"]["plan + footers"] / max(r["usd"], 1e-9)) for n, r in q.items()), key=lambda x: -x[1])


if __name__ == "__main__":
    import time

    t0 = time.time()
    r = run()
    print(r["rows"], r["file_bytes"], round(r["payload_share"], 3))
    for n, v in r["q"].items():
        print(f"{n:28s} ${v['usd']:6.2f} | tbl {v['est']['table size']:6.2f} expl {v['est']['EXPLAIN rows x width']:6.2f} "
              f"plan {v['est']['plan + footers']:6.2f} | over={v['over']:d} ratio={v['ratio']:.1f} peak={v['peak_rows']:,} planned={v['plan_peak_rows']:,} "
              + "".join("R" if v["refuse"][g] else "." for g in GUARDS))
    for g, s in score(r["q"]).items():
        print(g, s)
    print(round(time.time() - t0, 1), "s")
