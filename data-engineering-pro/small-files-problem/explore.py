"""The table is two million files: one fictional events table written as 1 to 4,096 Parquet files, the same three
queries through two real readers (DuckDB, pyarrow.dataset), and a filesystem that counts what they open and how many
separate reads they issue - a read call is what becomes a ranged GET on an object store.

Counts (files, read calls, bytes) are measured through the counting filesystem. Wall time is measured separately on
the native local path, median of repeats. Money and remote latency are a MODEL on top of the counts, with every price
and latency in ASSUMPTIONS so it can be attacked line by line. Seeded (Generator(230)), every value fictional.
"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import tempfile
import time
from typing import Any, Dict, List, Optional

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as pds
import pyarrow.parquet as pq
from fsspec.implementations.local import LocalFileSystem
from pyarrow.fs import FSSpecHandler, PyFileSystem

ROWS = 1_000_000
LAYOUTS = {  # name -> (files, row group size); the row group is capped by the file's own rows
    "1 file, 1 row group": (1, ROWS),
    "1 file, 8 row groups": (1, ROWS // 8),
    "8 files": (8, ROWS),
    "64 files": (64, ROWS),
    "512 files": (512, ROWS),
    "4,096 files": (4096, ROWS),
}
READERS = ("duckdb", "pyarrow")
HOUR = (dt.datetime(2026, 3, 4, 9), dt.datetime(2026, 3, 4, 10))
QUERIES = {
    "SUM(amount) (one column)": "SELECT sum(amount) FROM {t}",
    "one hour by event_ts": f"SELECT * FROM {{t}} WHERE event_ts >= TIMESTAMP '{HOUR[0]}' "
                            f"AND event_ts < TIMESTAMP '{HOUR[1]}'",
    "customer_id = 1234": "SELECT * FROM {t} WHERE customer_id = 1234",
}
# The money and latency model. Every number here is an assumption, not a measurement; change it and re-run.
ASSUMPTIONS = {
    "get_usd_per_1k": 0.0004,        # S3 Standard GET list price, us-east-1
    "put_usd_per_1k": 0.005,         # S3 Standard PUT/LIST list price, us-east-1
    "list_keys_per_call": 1000,      # keys returned per LIST page
    "first_byte_ms": 30.0,           # object-store time to first byte per request
    "parallel_requests": 16,         # requests a reader keeps in flight
    "throughput_mb_s": 200.0,        # sustained bytes per second once streaming
    "queries_per_day": 2000,         # a dashboard of 20 tiles refreshed every 15 min by a few users
}

STATS: Dict[str, Any] = {"opens": set(), "bytes": 0, "calls": 0}


class _Counted:
    """Wraps an open file; every read call and byte is added to STATS."""

    def __init__(self, f: Any) -> None:
        self._f = f

    def read(self, n: int = -1) -> bytes:
        b = self._f.read(n)
        STATS["bytes"] += len(b)
        STATS["calls"] += 1
        return b

    def readinto(self, buf: Any) -> int:
        n = self._f.readinto(buf)
        STATS["bytes"] += n or 0
        STATS["calls"] += 1
        return n

    def __getattr__(self, k: str) -> Any:
        return getattr(self._f, k)

    def __enter__(self) -> "_Counted":
        return self

    def __exit__(self, *a: Any) -> None:
        self._f.close()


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
        if "r" in mode:
            STATS["opens"].add(self._strip_protocol(path))
            return _Counted(f)
        return f


def make_events(seed: int = 230) -> pa.Table:
    """One day of events in arrival order: event_ts sorted (so each small file covers a time slice), customer_id
    random (so no file layout helps a lookup on it)."""
    rng = np.random.default_rng(seed)
    secs = np.sort(rng.integers(0, 86_400_000_000, ROWS))
    ts = np.datetime64("2026-03-04T00:00:00", "us") + secs.astype("timedelta64[us]")
    return pa.table({"event_id": np.arange(ROWS, dtype=np.int64),
                     "customer_id": rng.integers(1, 50_000, ROWS),
                     "event_ts": pa.array(ts, pa.timestamp("us")),
                     "amount": np.round(rng.gamma(2.0, 40.0, ROWS), 2),
                     "status": pa.array(rng.choice(["ok", "retry", "fail"], ROWS, p=[0.9, 0.08, 0.02]))})


def write_layout(t: pa.Table, files: int, row_group: int, root: str) -> int:
    """Split in arrival order, the way a streaming sink lands files. Returns bytes on disk."""
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    bounds = np.linspace(0, t.num_rows, files + 1).astype(int)
    for i in range(files):
        pq.write_table(t.slice(bounds[i], bounds[i + 1] - bounds[i]), os.path.join(root, f"part-{i:05d}.parquet"),
                       row_group_size=row_group)
    return sum(os.path.getsize(os.path.join(root, f)) for f in os.listdir(root))


def _duck(fs: Optional[CountingFS] = None) -> Any:
    con = duckdb.connect()
    if fs is not None:
        con.register_filesystem(fs)
    try:
        con.execute("SET enable_external_file_cache = false")
    except duckdb.Error:
        pass
    return con


def _arrow_query(name: str, ds: Any) -> pa.Table:
    if name.startswith("SUM"):
        return ds.to_table(columns=["amount"])
    f = pds.field
    if name.startswith("one hour"):
        return ds.to_table(filter=(f("event_ts") >= pa.scalar(HOUR[0], pa.timestamp("us")))
                           & (f("event_ts") < pa.scalar(HOUR[1], pa.timestamp("us"))))
    return ds.to_table(filter=f("customer_id") == 1234)


def _run_one(reader: str, name: str, root: str, fs: Optional[CountingFS]) -> int:
    """Rows returned (1 for the SUM). fs=None reads the native path, for timing."""
    if reader == "duckdb":
        src = f"count://{root}/*.parquet" if fs else f"{root}/*.parquet"
        con = _duck(fs)
        try:
            return len(con.execute(QUERIES[name].format(t=f"read_parquet('{src}')")).fetchall())
        finally:
            con.close()
    pfs = PyFileSystem(FSSpecHandler(fs)) if fs else None
    t = _arrow_query(name, pds.dataset(root, format="parquet", filesystem=pfs))
    return 1 if name.startswith("SUM") else t.num_rows


def count(reader: str, name: str, root: str) -> Dict[str, int]:
    STATS["opens"], STATS["bytes"], STATS["calls"] = set(), 0, 0
    rows = _run_one(reader, name, root, CountingFS())
    return {"rows": rows, "files": len(STATS["opens"]), "calls": STATS["calls"], "bytes": STATS["bytes"]}


def wall(reader: str, name: str, root: str, repeats: int = 5) -> float:
    ts: List[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        _run_one(reader, name, root, None)
        ts.append(time.perf_counter() - t0)
    return float(np.median(ts))


def remote_model(calls: int, nbytes: int, files: int, a: Dict[str, float] = ASSUMPTIONS) -> Dict[str, float]:
    """What the counted reads would cost on an object store: one GET per read call, LIST pages for the file listing,
    requests in waves of `parallel_requests`. Ignores every engine cache - a lower bound on requests, not a quote."""
    lists = int(np.ceil(files / a["list_keys_per_call"]))
    usd = calls * a["get_usd_per_1k"] / 1000 + lists * a["put_usd_per_1k"] / 1000
    secs = (np.ceil(calls / a["parallel_requests"]) + lists) * a["first_byte_ms"] / 1000 \
        + nbytes / (a["throughput_mb_s"] * 1e6)
    return {"usd": usd, "secs": round(float(secs), 3)}


def compact(src: str, dst: str, files: int) -> Dict[str, Any]:
    """Rewrite the small files as `files` files, measured: wall time, and the requests it would take remotely."""
    t0 = time.perf_counter()
    t = pds.dataset(src, format="parquet").to_table()
    nbytes = write_layout(t, files, 122_880, dst)
    secs = time.perf_counter() - t0
    src_files = len(os.listdir(src))
    return {"secs": round(secs, 2), "bytes": nbytes, "src_files": src_files, "dst_files": files}


def break_even(per_query_small: Dict[str, float], per_query_big: Dict[str, float], src_files: int,
               src_calls_full: int, dst_files: int, a: Dict[str, float] = ASSUMPTIONS) -> Dict[str, Any]:
    """Queries until one compaction has paid for itself in request dollars: compaction reads every source file once
    (src_calls_full GETs), PUTs the new files (multipart: 1 PUT each, they are small) and deletes the old ones (free on
    S3). Compute is left out on purpose - see the README for why that does not move the answer."""
    cost = src_calls_full * a["get_usd_per_1k"] / 1000 + dst_files * a["put_usd_per_1k"] / 1000
    saved = per_query_small["usd"] - per_query_big["usd"]
    n = None if saved <= 0 else int(np.ceil(cost / saved))
    return {"compaction_usd": round(cost, 6), "saved_per_query_usd": round(saved, 8), "queries": n,
            "saved_secs_per_query": round(per_query_small["secs"] - per_query_big["secs"], 3)}


def run(seed: int = 230, layouts: Optional[List[str]] = None, repeats: int = 5,
        timing: bool = True) -> Dict[str, Any]:
    t = make_events(seed)
    want = {"SUM(amount) (one column)": 1,
            "one hour by event_ts": int(pc.sum(pc.and_(
                pc.greater_equal(t["event_ts"], pa.scalar(HOUR[0], pa.timestamp("us"))),
                pc.less(t["event_ts"], pa.scalar(HOUR[1], pa.timestamp("us"))))).as_py()),
            "customer_id = 1234": int(pc.sum(pc.equal(t["customer_id"], 1234)).as_py())}
    base = tempfile.mkdtemp(prefix="sf230_")
    out: Dict[str, Any] = {"layouts": {}, "want": want, "seed": seed}
    try:
        for lay in layouts or list(LAYOUTS):
            files, rg = LAYOUTS[lay]
            root = os.path.join(base, f"l{files}_{rg}")
            on_disk = write_layout(t, files, rg, root)
            res: Dict[str, Any] = {"files": files, "bytes_on_disk": on_disk, "q": {}}
            for name in QUERIES:
                res["q"][name] = {}
                for rd in READERS:
                    m = count(rd, name, root)
                    m["ok"] = m["rows"] == want[name]
                    m["remote"] = remote_model(m["calls"], m["bytes"], files)
                    if timing:
                        m["wall_s"] = round(wall(rd, name, root, repeats), 4)
                    res["q"][name][rd] = m
            out["layouts"][lay] = res
        if "4,096 files" in out["layouts"] and timing:
            src = os.path.join(base, f"l4096_{ROWS}")
            out["compact_to_8"] = compact(src, os.path.join(base, "c8"), 8)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return out


if __name__ == "__main__":
    import json
    import sys

    r = run(repeats=3)
    for lay, v in r["layouts"].items():
        for name, q in v["q"].items():
            print(f"{lay:22s} {name:26s}", "  ".join(
                f"{rd}: {m['files']}f {m['calls']}c {m['bytes'] // 1000}kB {m.get('wall_s')}s ok={m['ok']} "
                f"${m['remote']['usd']:.6f} {m['remote']['secs']}s" for rd, m in q.items()))
    print(json.dumps({k: r[k] for k in r if k not in ("layouts",)}, default=str))
    sys.stdout.flush()
    os._exit(0)
