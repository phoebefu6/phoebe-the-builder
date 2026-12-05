"""Generate demo.ipynb.

Plumbing copied from `glob-semantics` (Day 219), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(220), seeds 1-30), so on a machine with all five engines the notebook reproduces evidence.txt.
Engines that will not start (no MySQL binary, no embedded PostgreSQL) are skipped, never faked.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/sql-identifier-quoting"


def extract(path: str) -> str:
    """Every top-level def, assignment, if-block and call, in source order (docstring dropped). Imports are left to HEADER."""
    src = open(path).read()
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    out: List[str] = []
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            continue
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.If, ast.Expr, ast.Try)):
            start = min([d.lineno for d in getattr(node, "decorator_list", [])] + [node.lineno]) - 1
            out.append("".join(lines[start : node.end_lineno]))
    return "\n\n".join(out).rstrip()


ENGINE = extract("explore.py")
EVIDENCE = extract("evidence.py")

HEADER = """from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np


class _E:  # evidence.py refers to the engine as E
    pass
"""

cells: List[Dict[str, Any]] = []
_N = 0


def _lines(src: str) -> List[str]:
    """nbformat wants each source line to KEEP its trailing newline."""
    return src.strip("\n").splitlines(keepends=True)


def _nid() -> str:
    global _N
    _N += 1
    return f"c{_N:02d}"


def md(src: str) -> None:
    cells.append({"cell_type": "markdown", "id": _nid(), "metadata": {}, "source": _lines(src)})


def code(src: str) -> None:
    cells.append(
        {
            "cell_type": "code",
            "id": _nid(),
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": _lines(src),
        }
    )


md(f"""
# The column name broke the query: one DDL, five engines, three different column names

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

`CREATE TABLE Orders (OrderID int)` is the same statement everywhere and stores three different things:
PostgreSQL folds it to `orderid`, MySQL, SQLite and DuckDB keep `OrderID`, and Snowflake (by the SQL standard)
would store `ORDERID`. Which spellings still find the column afterwards depends on the engine too.

1. The engine
2. One declaration, five engines
3. DDL each engine refuses, and two silent wrong answers
4. sqlglot's model against the engines
5. A 300-table warehouse referenced three ways
6. Over 30 seeds
7. The chart
8. Try your own

The engines are real and throwaway: PostgreSQL 16 embedded via `pgserver`, MySQL 5.7 started twice from a temp
data directory, SQLite and DuckDB in memory. On Colab/Binder only the engines that start are run.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. One row per table; column *i* holds the value *i*, so
a query that returns another column's value is caught even when it raises no error.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = run()
out = lines(r)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print("\\n".join(out[:2]))""")

md("""
## 2. One declaration, five engines

PostgreSQL stores the unquoted `OrderID` as `orderid`, after which `"OrderID"` no longer finds it. Declared quoted,
it is the reverse: only `"OrderID"` works. SQLite, DuckDB and MySQL match column names case-insensitively, quoted
or not. The result header differs too: for `SELECT orderid`, SQLite and DuckDB return the declared `OrderID`,
MySQL echoes what the query typed, PostgreSQL returns the folded name. A DataFrame keyed on that header breaks
when the engine changes.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. DDL each engine refuses

No two engines share a reserved-word list: `user` is refused only by PostgreSQL, `key` only by MySQL, `window` by
PostgreSQL and DuckDB. Two columns that differ only in case are legal in PostgreSQL and refused everywhere else.
And two answers come back wrong with no error, both in PostgreSQL: `SELECT user` returns the session user name
instead of the quoted `"user"` column, and `SELECT ID` returns the `"id"` column.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. sqlglot's model against the engines

sqlglot's normaliser agrees with PostgreSQL and MySQL on the stored name. For SQLite and DuckDB it lower-cases
every name, quoted or not. That is right for matching (both are case-insensitive) and wrong for the header the
engine returns, which keeps the declared case.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. A 300-table warehouse referenced three ways

A fictional warehouse (`Generator(220)`, 300 tables, 1,889 columns) in the column styles real schemas mix:
snake_case, CamelCase written bare, CamelCase quoted (what pandas `to_sql` and most ORMs emit), quoted reserved
words, case twins and names with spaces. The same DDL creates all 300 tables in PostgreSQL; the other four refuse
the 73 tables that hold a case twin. Referenced unquoted, PostgreSQL refuses 425 columns and returns another
value for 101 with no error. Quoting every name exactly as declared is the only style with no wrong answer in any
engine, and PostgreSQL still refuses 331 of those, because a bare CamelCase column was stored folded.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Over 30 seeds
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. The chart

The full figure is `sql_identifier_quoting.png` (built by `make_chart.py`). This is PostgreSQL alone.
""")

code("""if "PostgreSQL" in r["scored"]:
    pg = r["scored"]["PostgreSQL"]["queries"]
    qs = list(pg)
    fig, ax = plt.subplots(figsize=(9, 3.2))
    left = [0] * len(qs)
    for k, c in (("ok", "#7fb38f"), ("wrong", "#c0392b"), ("error", "#f2c94c")):
        vals = [pg[q][k] for q in qs]
        ax.barh(range(len(qs)), vals, left=left, color=c, label=k)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(range(len(qs)), qs, fontsize=9)
    ax.invert_yaxis()
    ax.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.12), ncol=3)
    ax.set_title(f"PostgreSQL: {r['meta']['cols']:,} columns, three ways to write the name", loc="left", fontsize=10)
    plt.tight_layout()
    plt.savefig("notebook_chart.png", dpi=120)
    plt.show()
else:
    print("PostgreSQL did not start here; see sql_identifier_quoting.png for the committed run.")""")

md("""
## Summary

- An unquoted name is folded to lower case by PostgreSQL, kept as typed by MySQL, SQLite and DuckDB, and folded to
  upper case by the standard (Snowflake, Oracle). One DDL, three stored names.
- Quoting makes PostgreSQL exact and case-sensitive; it changes nothing about matching in the other four.
- Reserved-word lists differ per engine, and in PostgreSQL `SELECT user` silently returns the session user.
- Case twins (`"id"` and `"ID"`) exist only in PostgreSQL, where the unquoted name silently picks the lower one.
- Pick one rule per warehouse: lower-case snake_case, never quoted, never a reserved word. Then every engine agrees.
""")

md("## 8. Try your own")

code("""# eng = SQLite()          # or DuckDB(), or Postgres() if pgserver is installed
# eng.run('CREATE TABLE t ("Amount" int)')
# eng.run("INSERT INTO t VALUES (5)")
# print(attempt(eng, "SELECT amount FROM t"), eng.describe("SELECT amount FROM t"))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you type
a CREATE TABLE and a SELECT: `pip install -r requirements.txt && streamlit run app.py`.
""")


def write() -> None:
    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.11"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    with open("demo.ipynb", "w") as f:
        json.dump(nb, f, indent=1, ensure_ascii=False)
    print(f"wrote demo.ipynb with {len(cells)} cells ({len(ENGINE.splitlines())} engine lines embedded)")


if __name__ == "__main__":
    write()
