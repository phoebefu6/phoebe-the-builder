"""The timestamp says 1970. One instant written as epoch seconds, ms, us and ns, and what each reader makes of it.

Part 1: the same instant as four integers through each reader's default call (no unit argument). A reader that
assumes a finer unit than the writer used returns a date in January 1970; one that assumes a coarser unit returns
year 58904 or an error. Part 2: eight unit-guessing rules (five hand-rolled ones people paste, three that ship in
real libraries: arrow.get, pandas.read_json, SQLite's 'auto' modifier) swept over every day from 1900 to 2200 in
each unit, to find the date ranges where each rule returns a wrong instant without an error. Part 3: a fictional
customer table (sign-up times, dates of birth) through every rule. Servers are real and throwaway: PostgreSQL 16
via pgserver, MySQL 5.7 from a temp datadir. Readers that will not start here are skipped, never faked.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

MYSQLD = os.environ.get("MYSQLD", "/opt/anaconda3/bin/mysqld")
NODE = shutil.which("node") or ""
UNITS = ["s", "ms", "us", "ns"]
NS = {"s": 10**9, "ms": 10**6, "us": 10**3, "ns": 1}  # nanoseconds per unit
EPOCH = dt.datetime(1970, 1, 1)
DAY_NS = 86400 * 10**9
YEAR_S = 31556952  # mean Gregorian year
PROBES = {"2026-12-08 00:00:00": 1796688000, "1970-06-15 00:00:00": 14256000}  # instant (UTC) -> epoch seconds
NOT_CONVERTED = "left as an integer"
FAR = "outside year 1-9999"


def value(ns: int, unit: str) -> int:
    """The integer a writer using `unit` stores for the instant `ns` nanoseconds after the epoch."""
    return ns // NS[unit]


def to_ns(x: Any) -> Any:
    """Normalise whatever a reader returned to integer nanoseconds since the epoch (UTC). None stays None."""
    if x is None or x is NOT_CONVERTED:
        return x
    if hasattr(x, "value") and hasattr(x, "tz_localize"):  # pandas Timestamp
        return int(x.value)
    if isinstance(x, str):
        try:
            x = dt.datetime.fromisoformat(x.strip().replace("Z", "+00:00"))
        except ValueError:
            return FAR
    if isinstance(x, dt.datetime):
        if x.tzinfo is not None:
            x = x.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return ((x - EPOCH) // dt.timedelta(microseconds=1)) * 1000
    raise TypeError(f"unexpected reader output {type(x).__name__}")


def show(ns: Any, raw: Any) -> str:
    if isinstance(ns, int):
        return (EPOCH + dt.timedelta(microseconds=ns // 1000)).strftime("%Y-%m-%d %H:%M:%S")
    return str(raw).splitlines()[0][:60]


def classify(res: Any, true_ns: int) -> str:
    """right / too early / too late / null / not converted / error, against the instant that was written."""
    if isinstance(res, Exception):
        return "error"
    if res is None:
        return "null"
    if res is NOT_CONVERTED:
        return "not converted"
    if res is FAR:
        return "too late"
    return "right" if res == true_ns else "too early" if res < true_ns else "too late"


def attempt(fn: Callable[[], Any]) -> Any:
    try:
        return fn()
    except Exception as e:  # noqa: BLE001 - every library has its own error class; the message is the finding
        return e


# ---------------------------------------------------------------- part 1: readers and their default unit


class Reader:
    name = ""
    note = ""

    def one(self, v: int) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        pass


class PyFromTimestamp(Reader):
    name, note = "datetime.fromtimestamp", "datetime.fromtimestamp(v, tz=UTC); documented as seconds"

    def one(self, v):
        return dt.datetime.fromtimestamp(v, dt.timezone.utc)


class PandasToDatetime(Reader):
    name, note = "pandas to_datetime", "pd.to_datetime(v), no unit= (the default is ns)"

    def one(self, v):
        import pandas as pd

        return pd.to_datetime(v)


class PandasReadJson(Reader):
    name, note = "pandas read_json", "pd.read_json on a column named created_at (it guesses the unit)"

    def column(self, vs: List[int]) -> List[Any]:
        import pandas as pd

        col = pd.read_json(io.StringIO(json.dumps([{"created_at": int(v)} for v in vs])))["created_at"]
        if not str(col.dtype).startswith("datetime"):
            return [NOT_CONVERTED] * len(vs)
        return list(col)

    def one(self, v):
        return self.column([v])[0]


class PolarsFromEpoch(Reader):
    name, note = "polars from_epoch", "pl.from_epoch(col), no time_unit= (the default is s)"

    def one(self, v):
        import polars as pl

        return pl.select(pl.from_epoch(pl.lit(v, dtype=pl.Int64))).item()


class PolarsCast(Reader):
    name, note = "polars cast Datetime", "pl.Series([v]).cast(pl.Datetime) (the default is us)"

    def one(self, v):
        import polars as pl

        return pl.Series([v]).cast(pl.Datetime)[0]


class ArrowGet(Reader):
    name, note = "arrow.get", "arrow.get(v) (it guesses s, ms or us from the size)"

    def one(self, v):
        import arrow

        return arrow.get(v).datetime


class Node(Reader):
    name, note = "Node new Date", "new Date(v).toISOString(); documented as ms"
    JS = ("const xs=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(xs.map(s=>{"
          "const d=new Date(Number(s));return isNaN(d)?null:d.toISOString()})))")

    def one(self, v):
        r = subprocess.run([NODE, "-e", self.JS], input=json.dumps([str(v)]), capture_output=True, text=True, check=True)
        return json.loads(r.stdout)[0]


class SQLite(Reader):
    def __init__(self, modifier: str = "") -> None:
        self.con = sqlite3.connect(":memory:")
        self.sql = f"SELECT datetime(?, '{modifier}')" if modifier else "SELECT datetime(?)"
        self.name = f"SQLite datetime(v, '{modifier}')" if modifier else "SQLite datetime(v)"
        self.note = {"": "a bare number is a Julian day", "unixepoch": "documented as seconds",
                     "auto": "it guesses Julian day or seconds from the size"}[modifier]

    def one(self, v):
        return self.con.execute(self.sql, (v,)).fetchone()[0]


class DuckDB(Reader):
    def __init__(self, fn: str, unit: str) -> None:
        import duckdb

        self.con = duckdb.connect()
        self.con.execute("SET TimeZone = 'UTC'")
        self.fn, self.name, self.note = fn, f"DuckDB {fn}", f"documented as {unit}"

    def one(self, v):
        return self.con.execute(f"SELECT {self.fn}(?::BIGINT)", [v]).fetchone()[0]


class Postgres(Reader):
    name, note = "PostgreSQL to_timestamp", "to_timestamp(v)::text, TIME ZONE UTC; documented as seconds"

    def __init__(self, srv: Any) -> None:
        import psycopg

        self.con = psycopg.connect(srv.get_uri(), autocommit=True)
        self.con.execute("SET TIME ZONE 'UTC'")
        self.version = self.con.execute("SHOW server_version").fetchone()[0]

    def one(self, v):
        return self.con.execute("SELECT to_timestamp(%s::bigint)::text", (v,)).fetchone()[0]

    def close(self):
        self.con.close()


class MySQLServer:
    def __init__(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="myepoch_")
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


class MySQL(Reader):
    name, note = "MySQL FROM_UNIXTIME", "FROM_UNIXTIME(v), time_zone +00:00; documented as seconds"

    def __init__(self, srv: MySQLServer) -> None:
        import pymysql

        self.con = pymysql.connect(unix_socket=srv.sock, user="root", autocommit=True)
        self.run("SET time_zone = '+00:00'")
        self.version = self.run("SELECT VERSION()")[0][0]

    def run(self, sql, params=None):
        with self.con.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    def one(self, v):
        return self.run("SELECT CAST(FROM_UNIXTIME(%s) AS CHAR)", (v,))[0][0]

    def close(self):
        self.con.close()


def in_process() -> List[Reader]:
    rs: List[Reader] = [PyFromTimestamp(), PandasToDatetime(), PandasReadJson(), PolarsFromEpoch(), PolarsCast(),
                        ArrowGet()]
    if NODE:
        rs.append(Node())
    return rs + [SQLite(), SQLite("unixepoch"), SQLite("auto"), DuckDB("to_timestamp", "seconds"),
                 DuckDB("epoch_ms", "ms"), DuckDB("make_timestamp", "us")]


def start_readers() -> Tuple[List[Reader], List[Any]]:
    rs, servers = in_process(), []
    try:
        import pgserver

        pgdir = tempfile.mkdtemp(prefix="pgepoch_")
        srv = pgserver.get_server(pgdir, cleanup_mode="stop")
        servers.append(("pg", srv, pgdir))
        rs.append(Postgres(srv))
    except Exception as e:  # noqa: BLE001 - pgserver missing or no binary for this platform
        print(f"PostgreSQL skipped: {type(e).__name__}: {str(e)[:80]}")
    if os.path.exists(MYSQLD):
        my = MySQLServer()
        servers.append(("my", my, None))
        rs.append(MySQL(my))
    return rs, servers


def stop_readers(rs: List[Reader], servers: List[Any]) -> None:
    for r in rs:
        attempt(r.close)
    for kind, srv, d in servers:
        if kind == "pg":
            srv.cleanup()
            shutil.rmtree(d, ignore_errors=True)
        else:
            srv.close()


def probe(r: Reader, true_ns: int, unit: str) -> Dict[str, Any]:
    raw = attempt(lambda: r.one(value(true_ns, unit)))
    ns = raw if isinstance(raw, Exception) else attempt(lambda: to_ns(raw))
    if isinstance(ns, Exception):
        text = f"{type(ns).__name__}: {str(ns).splitlines()[0][:70]}"
    else:
        text = "" if ns is None else show(ns, raw)
    return {"outcome": classify(ns, true_ns), "raw": text}


# ---------------------------------------------------------------- part 2: unit-guessing rules


def pick_digits(v: int) -> Optional[str]:
    """The pasted one: up to 10 digits is seconds, 13 is ms, 16 is us, more is ns."""
    n = len(str(abs(v)))
    return "s" if n <= 10 else "ms" if n <= 13 else "us" if n <= 16 else "ns"


def pick_digits_strict(v: int) -> Optional[str]:
    """Exactly 10 / 13 / 16 / 19 digits, anything else is refused."""
    return {10: "s", 13: "ms", 16: "us", 19: "ns"}.get(len(str(abs(v))))


def pick_magnitude(v: int) -> Optional[str]:
    """The other pasted one: below 1e11 is seconds, below 1e14 ms, below 1e17 us, else ns."""
    a = abs(v)
    return "s" if a < 1e11 else "ms" if a < 1e14 else "us" if a < 1e17 else "ns"


def _window(lo: int, hi: int) -> Callable[[int], Optional[str]]:
    def pick(v: int) -> Optional[str]:
        for u in UNITS:
            if lo <= 1970 + v * NS[u] / 1e9 / YEAR_S < hi:
                return u
        return None

    return pick


pick_window_1970 = _window(1970, 2100)  # the coarsest unit that lands in 1970-2100
pick_window_2000 = _window(2000, 2100)  # the coarsest unit that lands in 2000-2100


class Rule:
    """A unit guesser: read(v) returns integer ns since the epoch, None (refused), or raises (refused)."""

    def __init__(self, name: str, note: str, pick: Optional[Callable[[int], Optional[str]]] = None,
                 reader: Optional[Reader] = None) -> None:
        self.name, self.note, self.pick, self.reader = name, note, pick, reader

    def read(self, v: int) -> Any:
        if self.pick is not None:
            u = self.pick(v)
            return None if u is None else v * NS[u]
        ns = to_ns(self.reader.one(v))
        return None if ns is NOT_CONVERTED else ns

    def column(self, vs: List[int]) -> List[Any]:
        if isinstance(self.reader, PandasReadJson):  # pandas decides once for the whole column
            return [None if x is NOT_CONVERTED else to_ns(x) for x in self.reader.column(vs)]
        return [attempt(lambda v=v: self.read(int(v))) for v in vs]


def rules() -> List[Rule]:
    return [
        Rule("digit count", "<=10 digits s, <=13 ms, <=16 us, else ns", pick_digits),
        Rule("digit count, strict", "exactly 10/13/16/19 digits, else refuse", pick_digits_strict),
        Rule("magnitude", "<1e11 s, <1e14 ms, <1e17 us, else ns", pick_magnitude),
        Rule("lands in 1970-2100", "coarsest unit whose date is in 1970-2100, else refuse", pick_window_1970),
        Rule("lands in 2000-2100", "coarsest unit whose date is in 2000-2100, else refuse", pick_window_2000),
        Rule("arrow.get", "arrow library: above year 3000 in s try ms, then us", reader=ArrowGet()),
        Rule("pandas read_json", "pandas: first of s, ms, us, ns that fits in 1677-2262", reader=PandasReadJson()),
        Rule("SQLite 'auto'", "SQLite: 0-5373484.5 is a Julian day, else seconds", reader=SQLite("auto")),
    ]


def judge(rule: Rule, day: dt.date, unit: str) -> str:
    """right / wrong / refused for midnight UTC of `day`, written in `unit`."""
    true_ns = (day - dt.date(1970, 1, 1)).days * DAY_NS
    r = attempt(lambda: rule.read(value(true_ns, unit)))
    if r is None or isinstance(r, Exception):
        return "refused"
    return "right" if r == true_ns else "wrong"


SWEEP_FROM, SWEEP_TO = dt.date(1900, 1, 1), dt.date(2200, 1, 1)


def month_grid() -> List[dt.date]:
    out, y, m = [], SWEEP_FROM.year, 1
    while dt.date(y, m, 1) <= SWEEP_TO:
        out.append(dt.date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def sweep(rule: Rule, unit: str) -> List[Tuple[str, str, str]]:
    """[(first day, last day, outcome)] over 1900-2200: monthly samples, each change bisected to the day."""
    grid = month_grid()
    got = [judge(rule, d, unit) for d in grid]
    segs: List[Tuple[dt.date, str]] = [(grid[0], got[0])]
    for a, b, ga, gb in zip(grid, grid[1:], got, got[1:]):
        if ga == gb:
            continue
        lo, hi = a, b  # judge(lo) == ga, judge(hi) != ga
        while (hi - lo).days > 1:
            mid = lo + dt.timedelta(days=(hi - lo).days // 2)
            if judge(rule, mid, unit) == ga:
                lo = mid
            else:
                hi = mid
        segs.append((hi, gb))
    ends = [s[0] - dt.timedelta(days=1) for s in segs[1:]] + [SWEEP_TO]
    return [(s[0].isoformat(), e.isoformat(), s[1]) for s, e in zip(segs, ends)]


def sweep_daily(rule: Rule, unit: str) -> List[Tuple[str, str, str]]:
    """The same answer the slow way (every day). Used by the tests to check the bisection."""
    segs: List[List[Any]] = []
    d = SWEEP_FROM
    while d <= SWEEP_TO:
        g = judge(rule, d, unit)
        if segs and segs[-1][2] == g:
            segs[-1][1] = d.isoformat()
        else:
            segs.append([d.isoformat(), d.isoformat(), g])
        d += dt.timedelta(days=1)
    return [tuple(s) for s in segs]


# ---------------------------------------------------------------- part 3: a fictional customer table

COLUMNS = [("sign-up 2024-2026", "signup", "s"), ("sign-up 2024-2026", "signup", "ms"),
           ("sign-up 2024-2026", "signup", "us"), ("sign-up 2024-2026", "signup", "ns"),
           ("date of birth 1940-2008", "dob", "ms"), ("date of birth 1940-2008", "dob", "us"),
           ("born 1970-1972 only", "cohort", "ms")]


def _days(a: dt.date) -> int:
    return (a - dt.date(1970, 1, 1)).days


def make_customers(rng: np.random.Generator, n: int = 3000) -> Dict[str, List[int]]:
    """Fictional customers: true instants in ns. Sign-ups to the second, dates of birth at midnight UTC."""
    signup = rng.integers(_days(dt.date(2024, 1, 1)) * 86400, _days(dt.date(2027, 1, 1)) * 86400, n)
    dob = rng.integers(_days(dt.date(1940, 1, 1)), _days(dt.date(2009, 1, 1)), n)
    cohort = rng.integers(_days(dt.date(1970, 1, 1)), _days(dt.date(1973, 1, 1)), n)
    return {"signup": [int(x) * 10**9 for x in signup], "dob": [int(x) * DAY_NS for x in dob],
            "cohort": [int(x) * DAY_NS for x in cohort]}


def column_median_rule() -> Rule:
    r = Rule("magnitude of the column median", "one decision per column, from the median absolute value")

    def column(vs: List[int]) -> List[Any]:
        u = pick_magnitude(int(np.median(np.abs(np.array(vs, dtype=np.int64)))))
        return [int(v) * NS[u] for v in vs]

    r.column = column  # type: ignore[method-assign]
    return r


def scenario(rule: Rule, truth: List[int], unit: str) -> Dict[str, int]:
    got = rule.column([value(t, unit) for t in truth])
    out = {"right": 0, "wrong": 0, "refused": 0}
    for g, t in zip(got, truth):
        out["refused" if g is None or isinstance(g, Exception) else "right" if g == t else "wrong"] += 1
    return out
