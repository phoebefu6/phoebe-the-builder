"""Which day is 03/04/2026? One date string through 15 real readers, and what each one decides it means.

Each reader parses the same strings: ambiguous day/month, ISO, compact, dotted, two-digit years, partial dates
(a month with no day, a bare year, a bare number) and impossible dates (30 February). Every answer is compared
with the readings a person could defend and classed: the reading it chose (MDY, DMY, as written), filled (a
partial date completed with invented fields), rolled (an impossible date moved to a real one), misread (a date
nobody meant), null, or error. Then a fictional order file in three layouts goes through each reader's idiomatic
whole-column load. Servers are real and throwaway: PostgreSQL 16 via pgserver, MySQL 5.7 from a temp datadir.
Engines that will not start here are skipped, never faked.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import tempfile
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

MYSQLD = os.environ.get("MYSQLD", "/opt/anaconda3/bin/mysqld")
NODE = shutil.which("node") or ""
D = dt.date
BEFORE_YEAR_1 = "before year 1"  # SQLite reads a bare number as a Julian day; Python dates stop at year 1

# string -> the readings a person could defend. Empty dict: no complete date is written down.
PROBES: Dict[str, Dict[str, dt.date]] = {
    "03/04/2026": {"MDY": D(2026, 3, 4), "DMY": D(2026, 4, 3)},
    "13/04/2026": {"DMY": D(2026, 4, 13)},
    "04/13/2026": {"MDY": D(2026, 4, 13)},
    "2026-03-04": {"as written": D(2026, 3, 4)},
    "20260304": {"as written": D(2026, 3, 4)},
    "03.04.2026": {"DMY": D(2026, 4, 3), "MDY": D(2026, 3, 4)},
    "4 March 2026": {"as written": D(2026, 3, 4)},
    "04/03/26": {"MDY": D(2026, 4, 3), "DMY": D(2026, 3, 4)},
    "04/03/69": {"MDY": D(2069, 4, 3), "DMY": D(2069, 3, 4), "MDY 19xx": D(1969, 4, 3), "DMY 19xx": D(1969, 3, 4)},
    "March 2026": {},
    "2026-03": {},
    "March 4": {},
    "2026": {},
    "15": {},
    "2026-02-30": {},
    "31/04/2026": {},
}
PARTIAL = {"March 2026", "2026-03", "March 4", "2026", "15"}
INVALID = {"2026-02-30", "31/04/2026"}
OUTCOMES = ["as written", "MDY", "DMY", "MDY 19xx", "DMY 19xx", "filled", "rolled", "misread", "null", "error"]


def classify(res: Any, s: str) -> str:
    if isinstance(res, Exception):
        return "error"
    if res is None:
        return "null"
    if res is BEFORE_YEAR_1:
        return "misread"
    for name, d in PROBES[s].items():
        if res == d:
            return name
    if s in PARTIAL:
        return "filled"
    if s in INVALID:
        return "rolled"
    return "misread"


def as_date(x: Any) -> Optional[dt.date]:
    """Any library's date/timestamp scalar -> datetime.date, or None for every flavour of missing."""
    if x is None or x is BEFORE_YEAR_1:
        return x
    if hasattr(x, "as_py"):
        x = x.as_py()
    try:
        import pandas as pd

        if x is pd.NaT or (isinstance(x, float) and x != x):
            return None
        if isinstance(x, pd.Timestamp):
            return x.date()
    except ImportError:
        pass
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    if isinstance(x, str):  # SQLite date(), MySQL zero dates
        if x.startswith("0000-00-00"):
            return None
        sign = -1 if x.startswith("-") else 1
        y, m, d = x.lstrip("-").split("-")[:3]
        if sign < 0:
            return BEFORE_YEAR_1
        return D(int(y), int(m), int(d[:2]))
    if isinstance(x, (list, tuple)):  # Node [y, m, d]
        return D(*x) if x[0] >= 1 else BEFORE_YEAR_1
    raise TypeError(f"unknown date scalar {x!r}")


class Engine:
    """one(s): parse a single string. column(xs): this tool's idiomatic load of a whole column; an exception
    means the whole load was refused, a None element means that row came back empty."""

    name, note = "?", ""
    per_row = True  # column() = one() per element, each row failing on its own

    def one(self, s: str) -> Any:
        raise NotImplementedError

    def column(self, xs: List[str]) -> List[Any]:
        out = []
        for s in xs:
            r, _ = attempt(lambda: self.one(s))
            out.append(r)
        return out

    def close(self) -> None:
        pass


class IsoStrict(Engine):
    name, note = "date.fromisoformat", "Python's ISO-only reader (the control)"

    def one(self, s):
        return dt.date.fromisoformat(s)


class Dateutil(Engine):
    def __init__(self, dayfirst: bool = False) -> None:
        from dateutil import parser

        self.p, self.dayfirst = parser, dayfirst
        self.name = "dateutil dayfirst=True" if dayfirst else "dateutil"
        self.note = "parser.parse(s, dayfirst=True)" if dayfirst else "parser.parse(s), the default"

    def one(self, s):
        return self.p.parse(s, dayfirst=self.dayfirst).date()


class Pandas(Engine):
    per_row = False

    def __init__(self, dayfirst: bool = False) -> None:
        import pandas as pd

        self.pd, self.dayfirst = pd, dayfirst
        self.name = "pandas dayfirst=True" if dayfirst else "pandas"
        self.note = ("to_datetime(col, dayfirst=True)" if dayfirst else
                     "to_datetime(col): format guessed from the first value")

    def one(self, s):
        return self.column([s])[0]

    def column(self, xs):
        return [as_date(x) for x in self.pd.to_datetime(self.pd.Series(xs), dayfirst=self.dayfirst)]


class Polars(Engine):
    name, note, per_row = "polars", "str.to_date(): format inferred, no month-first slash pattern", False

    def __init__(self) -> None:
        import polars as pl

        self.pl = pl

    def one(self, s):
        return self.column([s])[0]

    def column(self, xs):
        return self.pl.Series(xs).str.to_date().to_list()


class PyArrow(Engine):
    name, note, per_row = "pyarrow", "cast(string -> date32)", False

    def __init__(self) -> None:
        import pyarrow as pa
        import pyarrow.compute as pc

        self.pa, self.pc = pa, pc

    def one(self, s):
        return self.column([s])[0]

    def column(self, xs):
        return [as_date(x) for x in self.pc.cast(self.pa.array(xs), self.pa.date32())]


class ArrowLib(Engine):
    name, note = "arrow", "arrow.get(s)"

    def __init__(self) -> None:
        import arrow

        self.a = arrow

    def one(self, s):
        return self.a.get(s).date()


class Node(Engine):
    """new Date(s), read back as the LOCAL calendar date in a given TZ - what a JS dashboard shows."""

    def __init__(self, tz: str) -> None:
        self.tz = tz
        self.name = f"Node new Date ({tz.split('/')[-1].replace('_', ' ')})"
        self.note = f"new Date(s), local date, TZ={tz}"

    JS = ("const a=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(a.map(s=>{"
          "const d=new Date(s);return isNaN(d)?null:[d.getFullYear(),d.getMonth()+1,d.getDate()]})))")

    def column(self, xs):
        r = subprocess.run([NODE, "-e", self.JS], input=json.dumps(xs), capture_output=True, text=True, check=True,
                           env={**os.environ, "TZ": self.tz})
        return [as_date(x) for x in json.loads(r.stdout)]

    def one(self, s):
        return self.column([s])[0]


class SQLite(Engine):
    name, note = "SQLite", "date(s); ISO text or a Julian day number"

    def __init__(self) -> None:
        import sqlite3

        self.con = sqlite3.connect(":memory:")

    def one(self, s):
        return as_date(self.con.execute("SELECT date(?)", (s,)).fetchone()[0])


class DuckDB(Engine):
    name, note, per_row = "DuckDB", "CAST(s AS DATE) on the column", False

    def __init__(self) -> None:
        import duckdb

        self.con = duckdb.connect()

    def one(self, s):
        return self.column([s])[0]

    def column(self, xs):
        import pandas as pd

        self.con.register("t", pd.DataFrame({"s": xs}))
        try:
            return [as_date(r[0]) for r in self.con.execute("SELECT CAST(s AS DATE) FROM t").fetchall()]
        finally:
            self.con.unregister("t")


class DuckCSV(Engine):
    name, note, per_row = "DuckDB read_csv", "read_csv auto-detect sniffs the date format", False

    def __init__(self) -> None:
        import duckdb

        self.con = duckdb.connect()
        self.dir = tempfile.mkdtemp(prefix="duckcsv_")

    def one(self, s):
        return self.column([s])[0]

    def column(self, xs):
        p = os.path.join(self.dir, "f.csv")
        with open(p, "w") as f:
            f.write("d\n" + "\n".join(xs) + "\n")
        rel = self.con.execute(f"SELECT d FROM read_csv('{p}', header=true)")
        if rel.description[0][1] not in ("DATE", "TIMESTAMP") and "DATE" not in str(rel.description[0][1]):
            rel.fetchall()
            raise ValueError(f"column sniffed as {rel.description[0][1]}, not a date")
        return [as_date(r[0]) for r in rel.fetchall()]

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class Postgres(Engine):
    per_row = False

    def __init__(self, srv: Any, style: str) -> None:
        import psycopg

        self.con = psycopg.connect(srv.get_uri(), autocommit=True)
        self.con.execute(f"SET DateStyle = 'ISO, {style}'")
        self.version = self.con.execute("SHOW server_version").fetchone()[0]
        self.name = f"PostgreSQL {style}"
        self.note = "DateStyle 'ISO, MDY' (the default)" if style == "MDY" else f"DateStyle 'ISO, {style}'"

    def one(self, s):
        return self.con.execute("SELECT %s::date", (s,)).fetchone()[0]

    def column(self, xs):
        self.con.execute("DROP TABLE IF EXISTS t; CREATE TEMP TABLE t (i int, d date)")
        with self.con.cursor().copy("COPY t (i, d) FROM STDIN") as cp:
            for i, s in enumerate(xs):
                cp.write_row((i, s))
        return [r[0] for r in self.con.execute("SELECT d FROM t ORDER BY i").fetchall()]

    def close(self):
        self.con.close()


class MySQLServer:
    def __init__(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="mydate_")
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
        time.sleep(1)

    def close(self) -> None:
        self.proc.terminate()
        self.proc.wait(timeout=60)
        shutil.rmtree(self.dir, ignore_errors=True)


class MySQL(Engine):
    per_row = False

    def __init__(self, srv: MySQLServer, strict: bool) -> None:
        import pymysql

        self.srv = srv
        self.con = pymysql.connect(unix_socket=srv.sock, user="root", autocommit=True)
        self.version = self.run("SELECT VERSION()")[0][0]
        if strict:
            self.name, self.note = "MySQL strict", "INSERT into a DATE column, 5.7 default sql_mode"
        else:
            self.name, self.note = "MySQL sql_mode=''", "INSERT into a DATE column, legacy mode"
            self.run("SET SESSION sql_mode = ''")
        self.run("CREATE DATABASE IF NOT EXISTS t")
        self.run("USE t")

    def run(self, sql, params=None):
        with self.con.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    def one(self, s):
        return self.column([s])[0]

    def column(self, xs):
        self.run("DROP TABLE IF EXISTS d")
        self.run("CREATE TABLE d (i INT, d DATE)")
        with self.con.cursor() as cur:
            cur.executemany("INSERT INTO d VALUES (%s, %s)", list(enumerate(xs)))
        return [as_date(r[1]) for r in self.run("SELECT i, CAST(d AS CHAR) FROM d ORDER BY i")]


def attempt(fn: Callable[[], Any]) -> Tuple[Any, bool]:
    """Call, return (result or the exception, whether a Python warning was raised)."""
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            r = fn()
        except Exception as e:  # noqa: BLE001 - every library has its own error class; the message is the finding
            r = e
    return r, bool(w)


def probe(eng: Engine, s: str) -> Dict[str, Any]:
    r, warned = attempt(lambda: as_date(eng.one(s)))
    out = classify(r, s)
    raw = f"{type(r).__name__}: {str(r).splitlines()[0][:80]}" if isinstance(r, Exception) else (
        r if r is None or isinstance(r, str) else r.isoformat())
    return {"outcome": out, "raw": raw, "warned": warned}


def in_process() -> List[Engine]:
    engs: List[Engine] = [IsoStrict(), Dateutil(), Dateutil(dayfirst=True), Pandas(), Pandas(dayfirst=True),
                          Polars(), PyArrow(), ArrowLib(), SQLite(), DuckDB(), DuckCSV()]
    if NODE:
        engs += [Node("Asia/Singapore"), Node("America/New_York")]
    return engs


def start_engines() -> Tuple[List[Engine], List[Any]]:
    """Every engine that will start here. In-process ones always do; servers are skipped, not faked."""
    engs, servers = in_process(), []
    try:
        import pgserver

        pgdir = tempfile.mkdtemp(prefix="pgdate_")
        srv = pgserver.get_server(pgdir, cleanup_mode="stop")
        servers.append(("pg", srv, pgdir))
        engs += [Postgres(srv, "MDY"), Postgres(srv, "DMY")]
    except Exception as e:  # noqa: BLE001 - pgserver missing or no binary for this platform
        print(f"PostgreSQL skipped: {type(e).__name__}: {str(e)[:80]}")
    if os.path.exists(MYSQLD):
        my = MySQLServer()
        servers.append(("my", my, None))
        engs += [MySQL(my, strict=True), MySQL(my, strict=False)]
    return engs, servers


def stop_engines(engs: List[Engine], servers: List[Any]) -> None:
    for e in engs:
        attempt(e.close)
    for kind, srv, d in servers:
        if kind == "pg":
            srv.cleanup()
            shutil.rmtree(d, ignore_errors=True)
        else:
            srv.close()


LAYOUTS = {"UK dd/mm/yyyy": "%d/%m/%Y", "US mm/dd/yyyy": "%m/%d/%Y", "ISO yyyy-mm-dd": "%Y-%m-%d"}


def make_orders(rng: np.random.Generator, n: int = 2000) -> Tuple[List[dt.date], np.ndarray]:
    """Fictional orders over 2026: a date and an amount. Order of rows is the order the export wrote them in."""
    days = rng.integers(0, 365, n)
    amt = np.round(np.exp(rng.normal(4.0, 0.8, n)), 2)
    return [D(2026, 1, 1) + dt.timedelta(days=int(x)) for x in days], amt


def scenario(eng: Engine, dates: List[dt.date], amt: np.ndarray, layout: str) -> Dict[str, Any]:
    """Load one column of order dates with the tool's idiomatic call. Count rows right / wrong / empty, the
    revenue booked to the wrong month, and whether the whole load was refused."""
    xs = [d.strftime(LAYOUTS[layout]) for d in dates]
    r, _ = attempt(lambda: eng.column(xs))
    total = float(amt.sum())
    res: Dict[str, Any] = {"rows": len(xs), "first_ambiguous": dates[0].day <= 12 and layout != "ISO yyyy-mm-dd"}
    if isinstance(r, Exception):
        res.update(refused=True, right=0, wrong=0, empty=0, wrong_month_share=0.0,
                   why=f"{type(r).__name__}: {str(r).splitlines()[0][:90]}")
        return res
    got = [x if isinstance(x, Exception) else as_date(x) for x in r]
    right = sum(g == d for g, d in zip(got, dates))
    empty = sum(g is None or isinstance(g, Exception) for g in got)
    bad_m = [i for i, (g, d) in enumerate(zip(got, dates))
             if g is not None and not isinstance(g, Exception)
             and (not isinstance(g, dt.date) or (g.year, g.month) != (d.year, d.month))]
    res.update(refused=False, right=right, wrong=len(xs) - right - empty, empty=empty,
               wrong_month_share=round(float(amt[bad_m].sum()) / total, 4) if bad_m else 0.0)
    return res


def ambiguous_share(dates: List[dt.date]) -> float:
    """Rows whose day is 12 or less: the ones a month-first and a day-first reader would both accept."""
    return sum(d.day <= 12 and d.day != d.month for d in dates) / len(dates)
