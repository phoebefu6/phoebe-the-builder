"""The filter did not prune: one Hive-partitioned Parquet table, one set of WHERE clauses that look harmless, three
real readers (DuckDB, pyarrow.dataset, pandas read_parquet(filters=)), and a filesystem that counts what they open.

Every reader goes through the same counting fsspec filesystem, so "pruned" is measured as files opened and bytes read,
not taken from an EXPLAIN plan. Each query is also checked for the right row count against an in-memory answer.
Seeded (Generator(229)), every value fictional.
"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as pds
import pyarrow.parquet as pq
from fsspec.implementations.local import LocalFileSystem
from pyarrow.fs import FSSpecHandler, PyFileSystem

DAYS, REGIONS, ROWS, ROW_GROUP = 90, ("eu", "us"), 1200, 200
START = dt.date(2026, 1, 1)
DAY = "2026-03-04"
PROMO = ["2026-02-14", "2026-03-04", "2026-03-27"]
READERS = ("duckdb", "duckdb-text", "pyarrow", "pandas")

STATS: Dict[str, Any] = {"opens": set(), "bytes": 0}


class _Counted:
    """Wraps an open file and adds every byte read to STATS."""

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

    def __enter__(self) -> "_Counted":
        return self

    def __exit__(self, *a: Any) -> None:
        self._f.close()


class CountingFS(LocalFileSystem):
    """Local disk under the count:// protocol. unstrip_protocol must keep count://, or DuckDB re-opens the globbed
    paths with its own native reader and nothing is counted (found in build)."""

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


def make_table(seed: int = 229, root: Optional[str] = None) -> Tuple[str, pd.DataFrame]:
    """90 days x 2 regions = 180 files, dt=YYYY-MM-DD/region=xx/part-0.parquet, rows sorted by event_ts inside a file
    (so row-group stats on event_ts are tight) and customer_id random (so its stats are useless)."""
    rng = np.random.default_rng(seed)
    root = root or tempfile.mkdtemp(prefix="pp229_")
    shutil.rmtree(root, ignore_errors=True)
    frames = []
    for d in range(DAYS):
        day = START + dt.timedelta(days=d)
        for region in REGIONS:
            secs = np.sort(rng.integers(0, 86_400, ROWS))
            ts = pd.Timestamp(day) + pd.to_timedelta(secs, unit="s")
            t = pa.table({"event_id": np.arange(ROWS, dtype=np.int64) + (d * 2 + REGIONS.index(region)) * ROWS,
                          "customer_id": rng.integers(1, 5_000, ROWS),
                          "event_ts": pa.array(ts.values, pa.timestamp("us")),
                          "amount": np.round(rng.gamma(2.0, 40.0, ROWS), 2)})
            path = os.path.join(root, f"dt={day}", f"region={region}")
            os.makedirs(path)
            pq.write_table(t, os.path.join(path, "part-0.parquet"), row_group_size=ROW_GROUP)
            frames.append(t.to_pandas().assign(dt=str(day), region=region))
    return root, pd.concat(frames, ignore_index=True)


# Each query: the truth (a pandas mask on the full table), the DuckDB SQL, and the pyarrow / pandas form, or None when
# that reader has no way to say it. "{t}" is the DuckDB table expression.
F = pds.field
Q = Dict[str, Any]


def _day_bounds() -> Tuple[pd.Timestamp, pd.Timestamp]:
    return pd.Timestamp(DAY), pd.Timestamp(DAY) + pd.Timedelta(days=1)


QUERIES: Dict[str, Q] = {
    "dt = '2026-03-04'": {
        "truth": lambda df: df.dt == DAY,
        "sql": f"dt = '{DAY}'",
        "pyarrow": F("dt") == DAY,
        "pandas": [("dt", "=", DAY)]},
    "dt = DATE '2026-03-04'": {
        "truth": lambda df: df.dt == DAY,
        "sql": f"dt = DATE '{DAY}'",
        "pyarrow": F("dt") == pa.scalar(dt.date(2026, 3, 4)),
        "pandas": [("dt", "=", dt.date(2026, 3, 4))]},
    "dt >= '2026-3-1' (no zero pad)": {
        "truth": lambda df: df.dt >= "2026-03-01",
        "sql": "dt >= '2026-3-1'",
        "pyarrow": F("dt") >= "2026-3-1",
        "pandas": [("dt", ">=", "2026-3-1")]},
    "dt BETWEEN 1 and 7 March": {
        "truth": lambda df: (df.dt >= "2026-03-01") & (df.dt <= "2026-03-07"),
        "sql": "dt BETWEEN '2026-03-01' AND '2026-03-07'",
        "pyarrow": (F("dt") >= "2026-03-01") & (F("dt") <= "2026-03-07"),
        "pandas": [("dt", ">=", "2026-03-01"), ("dt", "<=", "2026-03-07")]},
    "CAST(dt AS VARCHAR) = ...": {
        "truth": lambda df: df.dt == DAY,
        "sql": f"CAST(dt AS VARCHAR) = '{DAY}'",
        "pyarrow": F("dt").cast(pa.string()) == DAY,
        "pandas": None},
    "month of dt = March (function)": {
        "truth": lambda df: df.dt.str[:7] == "2026-03",
        "sql": "strftime(dt, '%Y-%m') = '2026-03'",
        "pyarrow": pc.utf8_slice_codeunits(F("dt"), 0, 7) == "2026-03",
        "pandas": None},
    "dt + 1 day = 5 March (arithmetic)": {
        "truth": lambda df: df.dt == DAY,
        "sql": "dt + INTERVAL 1 DAY = DATE '2026-03-05'",
        "pyarrow": None,
        "pandas": None},
    "py_udf(dt) = ... (Python UDF)": {
        "truth": lambda df: df.dt == DAY,
        "sql": f"py_iso(CAST(dt AS VARCHAR)) = '{DAY}'",
        "pyarrow": None,
        "pandas": None},
    "dt = ... OR amount > 400": {
        "truth": lambda df: (df.dt == DAY) | (df.amount > 400),
        "sql": f"dt = '{DAY}' OR amount > 400",
        "pyarrow": (F("dt") == DAY) | (F("amount") > 400),
        "pandas": [[("dt", "=", DAY)], [("amount", ">", 400)]]},
    "event_ts within the day (no dt)": {
        "truth": lambda df: (df.event_ts >= _day_bounds()[0]) & (df.event_ts < _day_bounds()[1]),
        "sql": f"event_ts >= TIMESTAMP '{DAY}' AND event_ts < TIMESTAMP '2026-03-05'",
        "pyarrow": (F("event_ts") >= pa.scalar(_day_bounds()[0], pa.timestamp("us")))
        & (F("event_ts") < pa.scalar(_day_bounds()[1], pa.timestamp("us"))),
        "pandas": [("event_ts", ">=", _day_bounds()[0]), ("event_ts", "<", _day_bounds()[1])]},
    "event_ts within the day AND dt = ...": {
        "truth": lambda df: df.dt == DAY,
        "sql": f"event_ts >= TIMESTAMP '{DAY}' AND event_ts < TIMESTAMP '2026-03-05' AND dt = '{DAY}'",
        "pyarrow": (F("event_ts") >= pa.scalar(_day_bounds()[0], pa.timestamp("us")))
        & (F("event_ts") < pa.scalar(_day_bounds()[1], pa.timestamp("us"))) & (F("dt") == DAY),
        "pandas": [("event_ts", ">=", _day_bounds()[0]), ("event_ts", "<", _day_bounds()[1]), ("dt", "=", DAY)]},
    "dt IN (literal list)": {
        "truth": lambda df: df.dt.isin(PROMO),
        "sql": "dt IN (" + ", ".join(f"'{d}'" for d in PROMO) + ")",
        "pyarrow": F("dt").isin(PROMO),
        "pandas": [("dt", "in", PROMO)]},
    "dt IN (SELECT d FROM promo_days)": {
        "truth": lambda df: df.dt.isin(PROMO),
        "sql": "dt IN (SELECT d FROM promo_days)",
        "pyarrow": None,
        "pandas": None},
    "JOIN promo_days ON dt": {
        "truth": lambda df: df.dt.isin(PROMO),
        "join": True,
        "sql": None,
        "pyarrow": None,
        "pandas": None},
    "dt = (SELECT max(d) FROM promo_days)": {
        "truth": lambda df: df.dt == max(PROMO),
        "sql": "dt = (SELECT max(d) FROM promo_days)",
        "pyarrow": None,
        "pandas": None},
    "lower(region) = 'eu' AND dt = ...": {
        "truth": lambda df: (df.region == "eu") & (df.dt == DAY),
        "sql": f"lower(region) = 'eu' AND dt = '{DAY}'",
        "pyarrow": (pc.utf8_lower(F("region")) == "eu") & (F("dt") == DAY),
        "pandas": None},
    "customer_id = 1234 (unsorted column)": {
        "truth": lambda df: df.customer_id == 1234,
        "sql": "customer_id = 1234",
        "pyarrow": F("customer_id") == 1234,
        "pandas": [("customer_id", "=", 1234)]},
}


def _measure(fn: Callable[[], int]) -> Dict[str, Any]:
    STATS["opens"], STATS["bytes"] = set(), 0
    try:
        rows = fn()
        err = None
    except Exception as e:  # noqa: BLE001 - a refusal is a result
        rows, err = None, f"{type(e).__name__}: {str(e).splitlines()[0][:90]}"
    return {"rows": rows, "files": len(STATS["opens"]), "bytes": STATS["bytes"], "error": err}


def _duck(fs: CountingFS) -> Any:
    """A fresh connection per query, external file cache off, so no footer is served from an earlier query."""
    con = duckdb.connect()
    con.register_filesystem(fs)
    try:
        con.execute("SET enable_external_file_cache = false")
    except duckdb.Error:  # older DuckDB has no such setting and no such cache
        pass
    con.create_function("py_iso", lambda x: str(x), ["VARCHAR"], "VARCHAR")
    con.execute("CREATE TABLE promo_days AS SELECT CAST(d AS DATE) AS d FROM (VALUES "
                + ", ".join(f"('{d}')" for d in PROMO) + ") v(d)")
    return con


def _read(reader: str, root: str, fs: CountingFS, q: Optional[Q]) -> Dict[str, Any]:
    """Every reader returns all columns of the matching rows, so bytes read are comparable. A fresh pyarrow dataset per
    query: a reused one keeps each fragment's footer after the first read and then 'prunes' by statistics with no I/O
    at all (found in build - it made a timestamp filter look like partition pruning)."""
    pfs = PyFileSystem(FSSpecHandler(fs))
    t = f"read_parquet('count://{root}/*/*/*.parquet', hive_partitioning = true)"
    if reader == "duckdb-text":  # the same table with partition values left as VARCHAR, as pyarrow reads them
        t = t.replace("hive_partitioning = true", "hive_partitioning = true, hive_types_autocast = false")
    if reader.startswith("duckdb"):
        if q is None:
            sql = f"SELECT * FROM {t}"
        elif q.get("join"):
            sql = f"SELECT e.* FROM {t} e JOIN promo_days p ON e.dt = p.d"
        else:
            sql = f"SELECT * FROM {t} WHERE {q['sql']}"
        con = _duck(fs)
        try:
            return _measure(lambda: con.execute(sql).to_arrow_table().num_rows)
        finally:
            con.close()
    if reader == "pyarrow":
        flt = None if q is None else q["pyarrow"]
        return _measure(lambda: pds.dataset(root, format="parquet", partitioning="hive", filesystem=pfs)
                        .to_table(filter=flt).num_rows)
    flt = None if q is None else q["pandas"]
    return _measure(lambda: len(pd.read_parquet(root, filesystem=pfs, filters=flt)))


def run(seed: int = 229, names: Optional[List[str]] = None) -> Dict[str, Any]:
    root, full = make_table(seed)
    fs = CountingFS()
    out: Dict[str, Any] = {}
    try:
        full_scan = {r: _read(r, root, fs, None)["bytes"] for r in READERS}
        for name in names or list(QUERIES):
            q = QUERIES[name]
            mask = q["truth"](full)
            want = int(mask.sum())
            need = int(full.loc[mask, ["dt", "region"]].drop_duplicates().shape[0])
            res: Dict[str, Any] = {}
            for r in READERS:
                expressible = bool(q["sql"] or q.get("join")) if r.startswith("duckdb") else q[r] is not None
                res[r] = _read(r, root, fs, q) if expressible else None
                if res[r] is not None:
                    res[r]["verdict"] = verdict(res[r], want, need, full_scan[r])
                    res[r]["pct_of_full"] = round(100 * res[r]["bytes"] / full_scan[r], 1)
            out[name] = {"want_rows": want, "need_files": need, **res}
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return {"queries": out, "total_files": DAYS * len(REGIONS), "full_scan_bytes": full_scan}


def verdict(m: Dict[str, Any], want: int, need: int, full_bytes: int) -> str:
    """REFUSED: raised. WRONG: no error, wrong row count. PRUNED: opened at most the files holding matching rows plus
    one (every reader opens one file to learn the schema). SCANNED: opened more than that; the bytes column says how
    much of a full scan row-group statistics saved."""
    if m["error"]:
        return "REFUSED"
    if m["rows"] != want:
        return "WRONG"
    if m["files"] <= need + 1:
        return "PRUNED"
    return "SCANNED"


if __name__ == "__main__":
    import json

    r = run()
    for k, v in r["queries"].items():
        print(f"{k:40s} want={v['want_rows']:>6} need={v['need_files']:>3}", end="  ")
        for rd in READERS:
            m = v[rd]
            print(f"{rd}={'-' if m is None else m['verdict'] + '/' + str(m['files']) + '/' + str(m['bytes'] // 1000) + 'k'}",
                  end="  ")
        print()
    print(json.dumps({k: r[k] for k in ("total_files", "full_scan_bytes")}))
    import sys
    sys.stdout.flush()
    os._exit(0)  # DuckDB holding a Python filesystem can hang interpreter shutdown (found in build)
