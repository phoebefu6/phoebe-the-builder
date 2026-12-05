"""The column name broke the query: one DDL, five real engines, three different column names.

Engines are real and throwaway: PostgreSQL 16 (pgserver, embedded), MySQL 5.7 started twice from a temp datadir
(lower_case_table_names=2, the macOS default, and =1, the Windows default), SQLite and DuckDB in memory. sqlglot's
identifier normaliser is run beside them as a model, and compared with what each engine actually stored.
Every table, column and value fictional.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

MYSQLD = os.environ.get("MYSQLD", "/opt/anaconda3/bin/mysqld")
MYSQL_BASE = os.path.dirname(os.path.dirname(MYSQLD))


class Engine:
    """One live connection. run() returns rows or raises; reset() gives an empty schema."""

    name = ""
    quote = '"'

    def run(self, sql: str) -> List[Tuple[Any, ...]]:
        raise NotImplementedError

    def describe(self, sql: str) -> List[str]:
        """Result-set column names, read off the cursor description."""
        raise NotImplementedError

    def columns(self, table: str) -> List[str]:
        return self.describe(f"SELECT * FROM {table}")

    def tables(self) -> List[str]:
        raise NotImplementedError

    def reset(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass

    def q(self, ident: str) -> str:
        return f"{self.quote}{ident}{self.quote}"


class SQLite(Engine):
    name = "SQLite"

    def __init__(self) -> None:
        import sqlite3

        self._mod = sqlite3
        self.reset()

    def reset(self) -> None:
        self.con = self._mod.connect(":memory:", isolation_level=None)

    def run(self, sql: str) -> List[Tuple[Any, ...]]:
        return self.con.execute(sql).fetchall()

    def describe(self, sql: str) -> List[str]:
        return [d[0] for d in self.con.execute(sql).description]

    def tables(self) -> List[str]:
        return [r[0] for r in self.run("SELECT name FROM sqlite_master WHERE type = 'table'")]


class DuckDB(Engine):
    name = "DuckDB"

    def __init__(self) -> None:
        import duckdb

        self._mod = duckdb
        self.reset()

    def reset(self) -> None:
        self.con = self._mod.connect()

    def run(self, sql: str) -> List[Tuple[Any, ...]]:
        return self.con.execute(sql).fetchall()

    def describe(self, sql: str) -> List[str]:
        return [d[0] for d in self.con.execute(sql).description]

    def tables(self) -> List[str]:
        return [r[0] for r in self.run("SELECT table_name FROM information_schema.tables")]


class Postgres(Engine):
    name = "PostgreSQL"

    def __init__(self) -> None:
        import pgserver
        import psycopg

        self.dir = tempfile.mkdtemp(prefix="pgid_")
        self.srv = pgserver.get_server(self.dir, cleanup_mode="stop")
        self.con = psycopg.connect(self.srv.get_uri(), autocommit=True)
        self.reset()

    def reset(self) -> None:
        self.con.execute("DROP SCHEMA IF EXISTS t CASCADE")
        self.con.execute("CREATE SCHEMA t")
        self.con.execute("SET search_path = t")

    def run(self, sql: str) -> List[Tuple[Any, ...]]:
        cur = self.con.execute(sql)
        return cur.fetchall() if cur.description else []

    def describe(self, sql: str) -> List[str]:
        return [d.name for d in self.con.execute(sql).description]

    def tables(self) -> List[str]:
        return [r[0] for r in self.run("SELECT tablename FROM pg_tables WHERE schemaname = 't'")]

    def close(self) -> None:
        self.con.close()
        self.srv.cleanup()
        shutil.rmtree(self.dir, ignore_errors=True)


class MySQL(Engine):
    quote = "`"

    def __init__(self, lctn: int) -> None:
        import pymysql

        self.name = f"MySQL lctn={lctn}"
        self.dir = tempfile.mkdtemp(prefix="myid_")
        data, self.sock = os.path.join(self.dir, "data"), os.path.join(self.dir, "s.sock")
        subprocess.run([MYSQLD, "--initialize-insecure", f"--datadir={data}", f"--basedir={MYSQL_BASE}",
                        f"--lower_case_table_names={lctn}"], check=True, capture_output=True)
        self.proc = subprocess.Popen(
            [MYSQLD, f"--datadir={data}", f"--basedir={MYSQL_BASE}", f"--socket={self.sock}", "--skip-networking",
             f"--pid-file={self.dir}/p.pid", f"--log-error={self.dir}/err.log", f"--lower_case_table_names={lctn}"])
        for _ in range(120):
            if os.path.exists(self.sock):
                break
            time.sleep(0.25)
        self.con = pymysql.connect(unix_socket=self.sock, user="root", autocommit=True)
        self.version = self.run("SELECT VERSION()")[0][0]
        self.reset()

    def reset(self) -> None:
        self.run("DROP DATABASE IF EXISTS t")
        self.run("CREATE DATABASE t")
        self.run("USE t")

    def run(self, sql: str) -> List[Tuple[Any, ...]]:
        with self.con.cursor() as cur:
            cur.execute(sql)
            return list(cur.fetchall())

    def describe(self, sql: str) -> List[str]:
        with self.con.cursor() as cur:
            cur.execute(sql)
            return [d[0] for d in cur.description]

    def tables(self) -> List[str]:
        return [r[0] for r in self.run("SHOW TABLES")]

    def close(self) -> None:
        self.con.close()
        self.proc.terminate()
        self.proc.wait(timeout=60)
        shutil.rmtree(self.dir, ignore_errors=True)


MYSQL_CODES = {"1060": "1060 duplicate column name", "1064": "1064 syntax error", "1054": "1054 unknown column",
               "1146": "1146 table doesn't exist"}


def mysql_available() -> bool:
    return os.path.exists(MYSQLD)


def start_engines() -> List[Engine]:
    """Every engine that will start here. SQLite and DuckDB always do; the servers are skipped, not faked."""
    engs: List[Engine] = []
    try:
        engs.append(Postgres())
    except Exception as e:  # noqa: BLE001 - pgserver missing or no binary for this platform
        print(f"PostgreSQL skipped: {type(e).__name__}: {str(e)[:80]}")
    if mysql_available():
        engs += [MySQL(2), MySQL(1)]
    return engs + [SQLite(), DuckDB()]


def attempt(eng: Engine, sql: str) -> Tuple[Optional[List[Tuple[Any, ...]]], Optional[str]]:
    try:
        return eng.run(sql), None
    except Exception as e:  # noqa: BLE001 - every driver has its own error class; the message is the finding
        msg = str(e).strip().splitlines()[0][:70]
        return None, MYSQL_CODES.get(msg.split(",")[0].strip("("), msg)


def portable(sql: str, eng: Engine) -> str:
    """The DDL is written once with double quotes; MySQL gets backticks (its default mode reads "x" as a string)."""
    return sql.replace('"', eng.quote)


# --- 1. fixed probes ---------------------------------------------------------------------------------------
DECLS = {
    "unquoted Orders(OrderID)": 'CREATE TABLE Orders (OrderID int)',
    'quoted "Orders"("OrderID")': 'CREATE TABLE "Orders" ("OrderID" int)',
}
REFS = ["OrderID", "orderid", "ORDERID", '"OrderID"', '"orderid"', '"ORDERID"']
DDL_PROBES = {
    'twin columns "id" and "ID"': 'CREATE TABLE twins ("id" int, "ID" int)',
    "reserved word order": "CREATE TABLE r1 (order int)",
    "reserved word user": "CREATE TABLE r2 (user int)",
    "reserved word rank": "CREATE TABLE r3 (rank int)",
    "reserved word key": "CREATE TABLE r4 (key int)",
    "reserved word window": "CREATE TABLE r5 (window int)",
    'quoted with a space "order date"': 'CREATE TABLE r6 ("order date" int)',
}


def fixed_probe(eng: Engine) -> Dict[str, Any]:
    out: Dict[str, Any] = {"decls": {}, "ddl": {}}
    for label, ddl in DECLS.items():
        eng.reset()
        eng.run(portable(ddl, eng))
        tab = portable('"Orders"', eng) if label.startswith("quoted") else "Orders"
        eng.run(f"INSERT INTO {tab} VALUES (7)")
        stored, stored_table = eng.columns(tab)[0], eng.tables()[0]
        refs, heads = {}, {}
        for r in REFS:
            rows, err = attempt(eng, f"SELECT {portable(r, eng)} FROM {tab}")
            refs[r] = "ok" if rows else "error"
            if rows:
                heads[r] = eng.describe(f"SELECT {portable(r, eng)} FROM {tab}")[0]
        tables = {}
        for t in ["orders", "Orders", "ORDERS", '"orders"', '"Orders"']:
            rows, err = attempt(eng, f"SELECT COUNT(*) FROM {portable(t, eng)}")
            tables[t] = "ok" if rows else "error"
        out["decls"][label] = {"stored": stored, "stored_table": stored_table, "column_refs": refs,
                               "headers": heads, "table_refs": tables}
    for label, ddl in DDL_PROBES.items():
        eng.reset()
        _, err = attempt(eng, portable(ddl, eng))
        out["ddl"][label] = err or "ok"
    eng.reset()
    eng.run(portable('CREATE TABLE u ("user" int)', eng))
    eng.run("INSERT INTO u VALUES (7)")
    rows, err = attempt(eng, "SELECT user FROM u")
    out["select_user_unquoted"] = err or ("the column (7)" if rows[0][0] == 7 else f"not the column: {rows[0][0]!r}")
    if out["ddl"]['twin columns "id" and "ID"'] == "ok":
        eng.reset()
        eng.run(portable('CREATE TABLE twins2 ("id" int, "ID" int)', eng))
        eng.run("INSERT INTO twins2 VALUES (1, 2)")
        out["twin_unquoted_ID"] = eng.run("SELECT ID FROM twins2")[0][0]
    return out


SQLGLOT_DIALECTS = {"PostgreSQL": "postgres", "MySQL lctn=2": "mysql", "MySQL lctn=1": "mysql", "SQLite": "sqlite",
                    "DuckDB": "duckdb", "Snowflake (model only)": "snowflake", "BigQuery (model only)": "bigquery"}


def sqlglot_stored(dialect: str) -> Dict[str, str]:
    """What sqlglot's normaliser says each declaration stores (unquoted and quoted CamelCase)."""
    import sqlglot
    from sqlglot.optimizer.normalize_identifiers import normalize_identifiers

    out = {}
    for label, ddl in DECLS.items():
        sql = ddl if dialect != "mysql" else ddl.replace('"', "`")
        e = normalize_identifiers(sqlglot.parse_one(sql, read=dialect), dialect=dialect)
        out[label] = e.find(sqlglot.exp.ColumnDef).this.name
    return out


# --- 2. a fictional 300-table warehouse ---------------------------------------------------------------------
WORDS = ["customer", "order", "amount", "created", "status", "region", "product", "price", "account", "event",
         "session", "channel", "country", "invoice", "payment", "balance", "score", "segment", "owner", "source"]
SUFFIX = ["id", "at", "code", "name", "total", "flag", "date", "count"]
RESERVED = ["order", "group", "user", "key", "rank", "window", "desc", "limit"]
STYLES = ["snake", "camel", "camel quoted", "reserved quoted", "case twin", "space quoted"]
STYLE_P = [0.45, 0.18, 0.2, 0.06, 0.05, 0.06]


def make_warehouse(rng: np.random.Generator, n_tables: int = 300) -> List[Dict[str, Any]]:
    """Each table: name and columns as (declared spelling, quoted?, style). Case twins come as a pair."""
    tables = []
    for t in range(n_tables):
        cols: List[Tuple[str, bool, str]] = []
        seen = set()
        for _ in range(int(rng.integers(4, 9))):
            st = str(rng.choice(STYLES, p=STYLE_P))
            w, s = str(rng.choice(WORDS)), str(rng.choice(SUFFIX))
            if st == "snake":
                c = [(f"{w}_{s}", False, st)]
            elif st == "camel":
                c = [(w.capitalize() + s.capitalize(), False, st)]
            elif st == "camel quoted":
                c = [(w.capitalize() + s.capitalize(), True, st)]
            elif st == "reserved quoted":  # what pandas to_sql and most ORMs emit for a column called order
                c = [(str(rng.choice(RESERVED)), True, st)]
            elif st == "case twin":
                c = [(f"{w}_id", True, st), (f"{w}_ID".replace(w, w.upper()), True, st)]
            else:
                c = [(f"{w} {s}", True, st)]
            for x in c:
                if x[0] not in seen:  # exact-spelling duplicates are a generator artefact, not a finding
                    seen.add(x[0])
                    cols.append(x)
        tables.append({"name": f"t{t:03d}", "cols": cols})
    return tables


QUERY_STYLES = ["as declared, unquoted", "lower-case, unquoted", "as declared, quoted"]


def ref(col: Tuple[str, bool, str], qstyle: str) -> str:
    name, _, _ = col
    if qstyle == "as declared, quoted" or " " in name:
        n = name.lower() if qstyle == "lower-case, unquoted" else name
        return f'"{n}"'
    return name.lower() if qstyle == "lower-case, unquoted" else name


def score(eng: Engine, tables: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Create every table, insert one row whose value i marks column i, then reference every column three ways.
    ok = got its own value, wrong = got another column's value with no error, error = refused."""
    eng.reset()
    res: Dict[str, Any] = {"tables": len(tables), "ddl_refused": 0, "ddl_refused_by_style": {},
                           "cols": 0, "queries": {q: {"ok": 0, "wrong": 0, "error": 0, "header_is_declared": 0, "wrong_by_style": {},
                                                      "error_by_style": {}} for q in QUERY_STYLES}}
    for t in tables:
        decl = ", ".join((f'"{n}"' if quoted else n) + " int" for n, quoted, _ in t["cols"])
        _, err = attempt(eng, portable(f"CREATE TABLE {t['name']} ({decl})", eng))
        if err:
            res["ddl_refused"] += 1
            for st in sorted({c[2] for c in t["cols"] if c[2] == "case twin"}) or ["other"]:
                res["ddl_refused_by_style"][st] = res["ddl_refused_by_style"].get(st, 0) + 1
            continue
        eng.run(f"INSERT INTO {t['name']} VALUES ({', '.join(str(i + 1) for i in range(len(t['cols'])))})")
        res["cols"] += len(t["cols"])
        for i, c in enumerate(t["cols"]):
            for qs in QUERY_STYLES:
                rows, err = attempt(eng, portable(f"SELECT {ref(c, qs)} FROM {t['name']}", eng))
                r = res["queries"][qs]
                if err:
                    r["error"] += 1
                    r["error_by_style"][c[2]] = r["error_by_style"].get(c[2], 0) + 1
                elif rows[0][0] == i + 1:
                    r["ok"] += 1
                    head = eng.describe(portable(f"SELECT {ref(c, qs)} FROM {t['name']}", eng))[0]
                    r["header_is_declared"] += head == c[0]
                else:
                    r["wrong"] += 1
                    r["wrong_by_style"][c[2]] = r["wrong_by_style"].get(c[2], 0) + 1
    return res
