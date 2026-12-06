"""The count went negative: one out-of-range integer through 16 real tools, and what each one does with it.

Each engine gets the same four column operations - store a value in a typed column, add one, sum, running total -
on int32, int64, uint32 and uint64. Every answer is compared with Python's exact integer and classed: exact, wrap
(two's complement, the bits kept), saturate (clamped to the type's limit), null, float (became a double), error, or
n/a (the tool has no such type or operation). Servers are real and throwaway: PostgreSQL 16 via pgserver, MySQL 5.7
from a temp datadir. Engines that will not start here are skipped, never faked.
"""

from __future__ import annotations

import ctypes
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

MYSQLD = os.environ.get("MYSQLD", "/opt/anaconda3/bin/mysqld")
NODE = shutil.which("node") or ""
TYPES = {"int32": (32, True), "int64": (64, True), "uint32": (32, False), "uint64": (64, False)}
NAN = float("nan")

# (label, op, type, input). op: store an int, store a float, add one, sum, running total (last value).
PROBES: List[Tuple[str, str, str, Any]] = [
    ("int32 <- 2,147,483,648", "store", "int32", 2**31),
    ("int32 <- -2,147,483,649", "store", "int32", -(2**31) - 1),
    ("uint32 <- -1", "store", "uint32", -1),
    ("uint64 <- -1", "store", "uint64", -1),
    ("int64 <- 2^63", "store", "int64", 2**63),
    ("int32 <- 3.0e9 (float)", "fstore", "int32", 3.0e9),
    ("int64 <- 1e19 (float)", "fstore", "int64", 1e19),
    ("int64 <- NaN (float)", "fstore", "int64", NAN),
    ("int32 max + 1", "add", "int32", 2**31 - 1),
    ("int64 max + 1", "add", "int64", 2**63 - 1),
    ("sum of int32 past 2^31", "sum", "int32", [2**30] * 3),
    ("sum of int64 past 2^63", "sum", "int64", [2**62] * 3),
    ("running total, int32", "cumsum", "int32", [2**30] * 3),
]
OUTCOMES = ["exact", "wrap", "saturate", "float", "null", "invented", "error", "n/a"]


class NA(Exception):
    """The tool has no such type or operation."""


def truth(op: str, v: Any) -> Optional[int]:
    if op in ("store", "fstore"):
        return None if isinstance(v, float) and math.isnan(v) else int(v)
    if op == "add":
        return v + 1
    return sum(v)


def wrap(v: int, ty: str) -> int:
    bits, signed = TYPES[ty]
    v &= (1 << bits) - 1
    return v - (1 << bits) if signed and v >= 1 << (bits - 1) else v


def bounds(ty: str) -> Tuple[int, int]:
    bits, signed = TYPES[ty]
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)


def classify(res: Any, want: Optional[int], ty: str) -> str:
    if isinstance(res, NA):
        return "n/a"
    if isinstance(res, Exception):
        return "error"
    if res is None:
        return "null"
    if isinstance(res, float):
        return "float" if not (want is not None and float(want) == res and abs(want) < 2**53) else "exact"
    if want is None:
        return "invented"
    if res == want:
        return "exact"
    if res == wrap(want, ty):
        return "wrap"
    if res in bounds(ty):
        return "saturate"
    return "other"


def plain(x: Any) -> Any:
    """Driver/array scalar -> Python int, float or None."""
    if x is None:
        return None
    try:
        import pandas as pd

        if x is pd.NA:
            return None
    except ImportError:
        pass
    if hasattr(x, "as_py"):
        x = x.as_py()
    if isinstance(x, (bool, np.bool_)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return float(x)
    if hasattr(x, "as_integer_ratio") and not isinstance(x, int):  # Decimal
        n, d = x.as_integer_ratio()
        return n // d if d == 1 else float(x)
    return int(x)


class Engine:
    name = "?"
    note = ""
    caught: List[str]

    def store(self, vals: List[Any], ty: str) -> List[Any]:
        raise NA()

    def add(self, vals: List[int], ty: str) -> List[Any]:
        raise NA()

    def sum(self, vals: List[int], ty: str) -> Any:
        raise NA()

    def cumsum(self, vals: List[int], ty: str) -> List[Any]:
        raise NA()

    def prepare(self, sites: np.ndarray, vals: np.ndarray, ty: str) -> None:
        self.groups = {int(k): [int(x) for x in vals[sites == k]] for k in np.unique(sites)}
        self.gty = ty

    def group_total(self) -> Dict[int, Any]:
        """Per-site total. Default: one call per site, so one site's error is that site's alone; SQL engines
        override with one GROUP BY, where an error is the whole query's."""
        return {k: attempt(lambda v=v: self.sum(v, self.gty))[0] for k, v in self.groups.items()}

    def group_running(self) -> Dict[int, Any]:
        return {k: attempt(lambda v=v: self.cumsum(v, self.gty))[0] for k, v in self.groups.items()}

    def close(self) -> None:
        pass


class PyInt(Engine):
    name, note = "Python int", "no fixed width: the control"

    def store(self, vals, ty):
        return [int(v) for v in vals]

    def add(self, vals, ty):
        return [v + 1 for v in vals]

    def sum(self, vals, ty):
        return sum(vals)

    def cumsum(self, vals, ty):
        return [int(x) for x in np.cumsum(np.array(vals, dtype=object))]


class CTypes(Engine):
    name, note = "ctypes", "c_int32(v).value"
    T = {"int32": ctypes.c_int32, "int64": ctypes.c_int64, "uint32": ctypes.c_uint32, "uint64": ctypes.c_uint64}

    def store(self, vals, ty):
        return [self.T[ty](v).value for v in vals]


class Struct(Engine):
    name, note = "struct.pack", "pack then unpack"
    F = {"int32": "<i", "int64": "<q", "uint32": "<I", "uint64": "<Q"}

    def store(self, vals, ty):
        return [struct.unpack(self.F[ty], struct.pack(self.F[ty], v))[0] for v in vals]


class Numpy(Engine):
    name, note = "numpy", "astype, array + 1, .sum(), np.cumsum"

    def store(self, vals, ty):
        return list(np.array(vals).astype(ty))

    def add(self, vals, ty):
        return list(np.array(vals, dtype=ty) + 1)

    def sum(self, vals, ty):
        return np.array(vals, dtype=ty).sum()

    def cumsum(self, vals, ty):
        return list(np.cumsum(np.array(vals, dtype=ty)))


class Pandas(Engine):
    name, note = "pandas", "Series.astype('int32'), + 1, .sum(), .cumsum()"

    def __init__(self, nullable: bool = False) -> None:
        import pandas as pd

        self.pd, self.nullable = pd, nullable
        if nullable:
            self.name, self.note = "pandas nullable", "astype('Int32'): the masked extension types"

    def t(self, ty: str) -> str:
        return ty.capitalize() if not self.nullable else {"int32": "Int32", "int64": "Int64", "uint32": "UInt32",
                                                             "uint64": "UInt64"}[ty]

    def ser(self, vals, ty):
        return self.pd.Series(vals, dtype=self.t(ty) if self.nullable else ty)

    def store(self, vals, ty):
        return list(self.pd.Series(vals).astype(self.t(ty) if self.nullable else ty))

    def add(self, vals, ty):
        return list(self.ser(vals, ty) + 1)

    def sum(self, vals, ty):
        return self.ser(vals, ty).sum()

    def cumsum(self, vals, ty):
        return list(self.ser(vals, ty).cumsum())


class Arrow(Engine):
    name, note = "pyarrow", "cast (safe), pc.add, pc.sum, pc.cumulative_sum"

    def __init__(self, checked: bool = False) -> None:
        import pyarrow as pa
        import pyarrow.compute as pc

        self.pa, self.pc, self.checked = pa, pc, checked
        if checked:
            self.name, self.note = "pyarrow checked", "add_checked, cumulative_sum_checked"

    def store(self, vals, ty):
        return self.pa.array(vals).cast(getattr(self.pa, ty)()).to_pylist()

    def add(self, vals, ty):
        a = self.pa.array(vals, getattr(self.pa, ty)())
        one = self.pa.scalar(1, getattr(self.pa, ty)())
        return (self.pc.add_checked(a, one) if self.checked else self.pc.add(a, one)).to_pylist()

    def sum(self, vals, ty):
        return self.pc.sum(self.pa.array(vals, getattr(self.pa, ty)())).as_py()

    def cumsum(self, vals, ty):
        a = self.pa.array(vals, getattr(self.pa, ty)())
        return (self.pc.cumulative_sum_checked(a) if self.checked else self.pc.cumulative_sum(a)).to_pylist()


class Polars(Engine):
    name, note = "polars", "cast (strict), + 1, .sum(), .cum_sum()"

    def __init__(self, strict: bool = True) -> None:
        import polars as pl

        self.pl, self.strict = pl, strict
        if not strict:
            self.name, self.note = "polars strict=False", "cast(strict=False)"

    def t(self, ty):
        return {"int32": self.pl.Int32, "int64": self.pl.Int64, "uint32": self.pl.UInt32, "uint64": self.pl.UInt64}[ty]

    def store(self, vals, ty):
        return self.pl.Series(vals).cast(self.t(ty), strict=self.strict).to_list()

    def add(self, vals, ty):
        return (self.pl.Series(vals, dtype=self.t(ty)) + 1).to_list()

    def sum(self, vals, ty):
        return self.pl.Series(vals, dtype=self.t(ty)).sum()

    def cumsum(self, vals, ty):
        return self.pl.Series(vals, dtype=self.t(ty)).cum_sum().to_list()


class Node(Engine):
    name, note = "Node typed arrays", "new Int32Array(1)[0] = v; BigInt64Array for 64-bit"
    JS = r"""
const [vals, ty, isf] = JSON.parse(process.argv[1]);
const T = {int32: Int32Array, uint32: Uint32Array, int64: BigInt64Array, uint64: BigUint64Array}[ty];
const a = new T(vals.length);
const out = [];
vals.forEach((v, i) => {
  try { a[i] = ty.endsWith('64') ? (isf ? Number(v) : BigInt(v)) : Number(v); out.push(String(a[i])); }
  catch (e) { out.push('ERR ' + e.constructor.name + ': ' + e.message); }
});
console.log(JSON.stringify(out));
"""

    def store(self, vals, ty):
        isf = isinstance(vals[0], float)
        arg = json.dumps([[repr(v) if isf else str(v) for v in vals], ty, isf])
        out = json.loads(subprocess.run([NODE, "-e", self.JS, arg], capture_output=True, text=True, check=True).stdout)
        if out[0].startswith("ERR"):
            raise TypeError(out[0][4:])
        return [int(x) for x in out]


class SQL(Engine):
    TY: Dict[str, str] = {}
    windows = True

    def run(self, sql: str, params: Any = None) -> List[Tuple[Any, ...]]:
        raise NotImplementedError

    def lit(self, v: Any) -> str:
        return str(v)

    def flit(self, v: float) -> str:
        return repr(v)

    def ty(self, ty: str) -> str:
        if ty not in self.TY:
            raise NA()
        return self.TY[ty]

    def table(self, name: str, cols: str) -> None:
        self.run(f"DROP TABLE IF EXISTS {name}")
        self.run(f"CREATE TABLE {name} ({cols})")

    def store(self, vals, ty):
        self.table("s", f"i INTEGER, c {self.ty(ty)}")
        f = self.flit if isinstance(vals[0], float) else self.lit
        self.run("INSERT INTO s VALUES " + ", ".join(f"({i}, {f(v)})" for i, v in enumerate(vals)))
        return [plain(r[0]) for r in self.run("SELECT c FROM s ORDER BY i")]

    def load(self, vals, ty) -> None:
        self.table("s", f"i INTEGER, c {self.ty(ty)}")
        self.run("INSERT INTO s VALUES " + ", ".join(f"({i}, {self.lit(v)})" for i, v in enumerate(vals)))

    def add(self, vals, ty):
        self.load(vals, ty)
        return [plain(r[0]) for r in self.run("SELECT c + 1 FROM s ORDER BY i")]

    def sum(self, vals, ty):
        self.load(vals, ty)
        return plain(self.run("SELECT SUM(c) FROM s")[0][0])

    def cumsum(self, vals, ty):
        if not self.windows:
            raise NA()
        self.load(vals, ty)
        return [plain(r[0]) for r in self.run("SELECT SUM(c) OVER (ORDER BY i) FROM s ORDER BY i")]

    def bulk(self, sites: np.ndarray, days: np.ndarray, vals: np.ndarray) -> None:
        raise NotImplementedError

    def prepare(self, sites, vals, ty):
        self.table("clicks", f"site INTEGER, day INTEGER, n {self.ty(ty)}")
        days = np.concatenate([np.arange((sites == k).sum()) for k in np.unique(sites)])
        self.bulk(sites, days, vals)

    def group_total(self):
        return {int(k): plain(t) for k, t in self.run("SELECT site, SUM(n) FROM clicks GROUP BY site")}

    def group_running(self):
        if not self.windows:
            raise NA()
        run: Dict[int, List[Any]] = {}
        for k, t in self.run("SELECT site, SUM(n) OVER (PARTITION BY site ORDER BY day) FROM clicks ORDER BY site, day"):
            run.setdefault(int(k), []).append(plain(t))
        return run

    def store_totals(self, totals: List[int], ty: str) -> List[Any]:
        """INSERT ... SELECT of every site's total into one typed column: the summary-table load."""
        self.table("tot", f"i INTEGER, t {self.TY['int64'] if 'int64' in self.TY else 'INTEGER'}")
        self.run("INSERT INTO tot VALUES " + ", ".join(f"({i}, {v})" for i, v in enumerate(totals)))
        self.table("summary", f"i INTEGER, c {self.ty(ty)}")
        self.run("INSERT INTO summary SELECT i, t FROM tot")
        return [plain(r[0]) for r in self.run("SELECT c FROM summary ORDER BY i")]


class SQLite(SQL):
    name, note = "SQLite", "one 8-byte INTEGER; overflow turns REAL"
    TY = {"int32": "INTEGER", "int64": "INTEGER"}

    def __init__(self) -> None:
        import sqlite3

        self.con = sqlite3.connect(":memory:")

    def run(self, sql, params=None):
        return self.con.execute(sql, params or ()).fetchall()

    def store(self, vals, ty):
        if isinstance(vals[0], float):  # SQLite has no NaN literal; a bound NaN is what a driver sends
            self.table("s", f"i INTEGER, c {self.ty(ty)}")
            self.con.executemany("INSERT INTO s VALUES (?, ?)", list(enumerate(vals)))
            return [plain(r[0]) for r in self.run("SELECT c FROM s ORDER BY i")]
        return super().store(vals, ty)

    def bulk(self, sites, days, vals):
        self.con.executemany("INSERT INTO clicks VALUES (?, ?, ?)", zip(sites.tolist(), days.tolist(), vals.tolist()))


class DuckDB(SQL):
    name, note = "DuckDB", "INTEGER, BIGINT, UINTEGER, UBIGINT"
    TY = {"int32": "INTEGER", "int64": "BIGINT", "uint32": "UINTEGER", "uint64": "UBIGINT"}

    def __init__(self) -> None:
        import duckdb

        self.con = duckdb.connect()

    def run(self, sql, params=None):
        return self.con.execute(sql, params or []).fetchall()

    def flit(self, v):
        return f"CAST('{v!r}' AS DOUBLE)"

    def bulk(self, sites, days, vals):
        import pandas as pd

        self.con.register("df_clicks", pd.DataFrame({"site": sites, "day": days, "n": vals}))
        self.run("INSERT INTO clicks SELECT site, day, n FROM df_clicks")
        self.con.unregister("df_clicks")


class Postgres(SQL):
    name, note = "PostgreSQL", "integer, bigint; no unsigned types"
    TY = {"int32": "integer", "int64": "bigint"}

    def __init__(self) -> None:
        import pgserver
        import psycopg

        self.dir = tempfile.mkdtemp(prefix="pgint_")
        self.srv = pgserver.get_server(self.dir, cleanup_mode="stop")
        self.con = psycopg.connect(self.srv.get_uri(), autocommit=True)

    def run(self, sql, params=None):
        cur = self.con.execute(sql, params)
        return cur.fetchall() if cur.description else []

    def flit(self, v):
        return f"'{v!r}'::float8"

    def bulk(self, sites, days, vals):
        with self.con.cursor().copy("COPY clicks (site, day, n) FROM STDIN") as cp:
            for row in zip(sites.tolist(), days.tolist(), vals.tolist()):
                cp.write_row(row)

    def close(self):
        self.con.close()
        self.srv.cleanup()
        shutil.rmtree(self.dir, ignore_errors=True)


class MySQLServer:
    def __init__(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="myint_")
        base = os.path.dirname(os.path.dirname(MYSQLD))
        data, self.sock = os.path.join(self.dir, "data"), os.path.join(self.dir, "s.sock")
        subprocess.run([MYSQLD, "--initialize-insecure", f"--datadir={data}", f"--basedir={base}"],
                       check=True, capture_output=True)
        self.proc = subprocess.Popen([MYSQLD, f"--datadir={data}", f"--basedir={base}", f"--socket={self.sock}",
                                      "--skip-networking", f"--pid-file={self.dir}/p.pid",
                                      f"--log-error={self.dir}/err.log"])
        for _ in range(120):
            if os.path.exists(self.sock):
                break
            time.sleep(0.25)

    def close(self) -> None:
        self.proc.terminate()
        self.proc.wait(timeout=60)
        shutil.rmtree(self.dir, ignore_errors=True)


class MySQL(SQL):
    TY = {"int32": "INT", "int64": "BIGINT", "uint32": "INT UNSIGNED", "uint64": "BIGINT UNSIGNED"}
    windows = False  # 5.7 has no window functions

    def __init__(self, srv: MySQLServer, strict: bool) -> None:
        import pymysql

        self.warned = 0
        self.srv = srv
        self.con = pymysql.connect(unix_socket=srv.sock, user="root", autocommit=True)
        self.version = self.run("SELECT VERSION()")[0][0]
        if strict:
            self.name, self.note = "MySQL strict", "5.7 default sql_mode (STRICT_TRANS_TABLES)"
        else:
            self.name, self.note = "MySQL sql_mode=''", "the legacy mode many old servers still run"
            self.run("SET SESSION sql_mode = ''")
        self.run("CREATE DATABASE IF NOT EXISTS t")
        self.run("USE t")

    def run(self, sql, params=None):
        with self.con.cursor() as cur:
            cur.execute(sql, params)
            rows = list(cur.fetchall())
            self.warned += getattr(cur._result, "warning_count", 0) or 0
            return rows

    def flit(self, v):
        if math.isnan(v):
            raise NA()  # MySQL has no NaN
        return repr(v)

    def bulk(self, sites, days, vals):
        with self.con.cursor() as cur:
            cur.executemany("INSERT INTO clicks VALUES (%s, %s, %s)", list(zip(sites.tolist(), days.tolist(),
                                                                                vals.tolist())))


def attempt(fn: Callable[[], Any]) -> Tuple[Any, bool]:
    """Call, return (result or the exception, whether a Python warning was raised)."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001 - every library has its own error class; the message is the finding
            r = e
    return r, bool(w)


def probe(eng: Engine, op: str, ty: str, v: Any) -> Dict[str, Any]:
    if isinstance(eng, MySQL):
        eng.warned = 0

    def fn() -> Any:
        if op in ("store", "fstore"):
            return plain(eng.store([v], ty)[0])
        if op == "add":
            return plain(eng.add([v], ty)[0])
        if op == "sum":
            return plain(eng.sum(v, ty))
        return plain(eng.cumsum(v, ty)[-1])

    r, warned = attempt(fn)
    if isinstance(eng, MySQL) and not isinstance(r, Exception) and eng.warned:
        warned = True
    want = truth(op, v)
    out = classify(r, want, ty)
    raw = f"{type(r).__name__}: {str(r).splitlines()[0][:90]}" if isinstance(r, Exception) and out != "n/a" else r
    return {"outcome": out, "raw": raw if out != "n/a" else None, "warned": warned}


def start_engines() -> List[Engine]:
    """Every engine that will start here. In-process ones always do; servers are skipped, not faked."""
    engs: List[Engine] = [PyInt(), CTypes(), Struct(), Numpy(), Pandas(), Pandas(nullable=True), Arrow(),
                          Arrow(checked=True), Polars(), Polars(strict=False)]
    if NODE:
        engs.append(Node())
    engs += [SQLite(), DuckDB()]
    try:
        engs.append(Postgres())
    except Exception as e:  # noqa: BLE001 - pgserver missing or no binary for this platform
        print(f"PostgreSQL skipped: {type(e).__name__}: {str(e)[:80]}")
    if os.path.exists(MYSQLD):
        srv = MySQLServer()
        engs += [MySQL(srv, strict=True), MySQL(srv, strict=False)]
    return engs


def stop_engines(engs: List[Engine]) -> None:
    srvs = {id(e.srv): e.srv for e in engs if isinstance(e, MySQL)}
    for e in engs:
        if isinstance(e, MySQL):
            e.con.close()
        else:
            e.close()
    for s in srvs.values():
        s.close()


def make_clicks(rng: np.random.Generator, sites: int = 300, days: int = 365) -> Tuple[np.ndarray, np.ndarray]:
    """Fictional daily page views per site for one year; annual totals spread around 1 billion (lognormal)."""
    scale = np.exp(rng.normal(np.log(0.9e9), 0.9, sites)) / days
    daily = np.rint(scale[:, None] * rng.lognormal(0, 0.35, (sites, days))).astype(np.int64)
    return np.repeat(np.arange(sites), days), daily.ravel()


def scenario(eng: Engine, sites: np.ndarray, vals: np.ndarray) -> Dict[str, Any]:
    """Annual total per site, running total per site, and loading the correct totals into an int32 column."""
    want_tot = {int(s): int(vals[sites == s].sum()) for s in np.unique(sites)}
    over = {s for s, t in want_tot.items() if t > 2**31 - 1}
    res: Dict[str, Any] = {"sites": len(want_tot), "over": len(over)}
    eng.prepare(sites, vals, "int32")
    r, _ = attempt(eng.group_total)
    if not isinstance(r, Exception) and all(isinstance(x, NA) for x in r.values()):
        r = NA()
    if isinstance(r, Exception):
        res["total"] = {"n/a" if isinstance(r, NA) else "error": len(want_tot)}
    else:
        res["total"] = tally({s: classify(r[s] if isinstance(r[s], Exception) else plain(r[s]), want_tot[s], "int32")
                              for s in want_tot})
    r, _ = attempt(eng.group_running)
    if not isinstance(r, Exception) and all(isinstance(x, NA) for x in r.values()):
        r = NA()
    if isinstance(r, Exception):
        res["running"] = {"n/a" if isinstance(r, NA) else "error": len(want_tot)}
    else:
        first_bad, neg, err = [], 0, 0
        for s in want_tot:
            if isinstance(r[s], Exception):
                err += 1
                continue
            cs = np.cumsum(vals[sites == s].astype(object))
            got = [plain(x) for x in r[s]]
            bad = [i for i, (a, b) in enumerate(zip(got, cs)) if a != b]
            if bad:
                first_bad.append(bad[0] + 1)
            neg += any(isinstance(x, int) and x < 0 for x in got)
        res["running"] = {"wrong": len(first_bad), "went_negative": neg, "error": err,
                          "first_wrong_day": int(np.median(first_bad)) if first_bad else None}
    totals = [want_tot[s] for s in sorted(want_tot)]
    st_fn = (lambda: eng.store_totals(totals, "int32")) if isinstance(eng, SQL) else (lambda: eng.store(totals, "int32"))
    r, _ = attempt(st_fn)
    if isinstance(r, Exception):
        res["load"] = {"n/a" if isinstance(r, NA) else "error (whole load)": len(totals)}
    else:
        res["load"] = tally({i: classify(plain(x), t, "int32") for i, (x, t) in enumerate(zip(r, totals))})
    if isinstance(eng, Struct):  # struct packs one value at a time: only the oversize rows fail
        res["load"] = tally({i: probe(eng, "store", "int32", t)["outcome"] for i, t in enumerate(totals)})
    return res


def tally(d: Dict[Any, str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in d.values():
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: OUTCOMES.index(kv[0]) if kv[0] in OUTCOMES else 99))


def pyarrow_infer_2_63() -> Any:
    """pa.array([2**63]) with no type: does Arrow even get as far as a cast?"""
    import pyarrow as pa

    return pa.array([2**63]).type
