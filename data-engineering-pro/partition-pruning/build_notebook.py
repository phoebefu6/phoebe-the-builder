"""Generate demo.ipynb.

Plumbing copied from `schema-evolution-compat` (Day 228), content written fresh. The engine is EXTRACTED from
explore.py and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module,
and an import-time write would replace the executed notebook with a blank one.

Seeded (Generator(229), seeds 1-30), so the notebook reproduces evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/partition-pruning"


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

import datetime as dt
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import duckdb
except ImportError:  # Colab / Binder
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "duckdb"], check=True)
    import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as pds
import pyarrow.parquet as pq
from fsspec.implementations.local import LocalFileSystem
from pyarrow.fs import FSSpecHandler, PyFileSystem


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
# The filter did not prune: one partitioned table, seventeen WHERE clauses, four readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A fictional events table is written as Hive-partitioned Parquet: 90 days x 2 regions = 180 files
(`dt=2026-03-04/region=eu/part-0.parquet`), 1,200 rows each. Seventeen WHERE clauses that look harmless go through
four readers - **DuckDB** (which types `dt` as DATE), the **same DuckDB with dt left as text**, **pyarrow.dataset** and
**pandas `read_parquet(filters=)`** (both read `dt` as text). Every reader goes through one counting filesystem, so
"pruned" is **measured** as files opened and bytes read, not read off an EXPLAIN plan; every result is also checked
against the right row count.

1. The engine
2. Every query, every reader
3. Same rows, different cost
4. No error, wrong rows
5. Per reader
6. Over 30 seeds
7. The chart
8. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The readers are the real libraries. The counting
filesystem must keep its `count://` prefix when DuckDB asks for a path back, or DuckDB re-opens the files with its
own native reader and nothing is counted - a test proves the counter sees all 180 files of an unfiltered read in
every reader.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. Every query, every reader

The folk rule is "never wrap the partition column in a function". Here it does not hold: DuckDB and pyarrow decide
pruning by evaluating the filter on the partition **values** from the file paths, so a cast, `strftime`, date
arithmetic and even a **Python UDF** on `dt` still open only the files they need. What does open all 180 files is a
filter on a data column - `event_ts` within the day, an `OR` with `amount`, an unsorted `customer_id`.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Same rows, different cost

The timestamp filter returns exactly the rows `dt = '2026-03-04'` returns, and opens 180 files instead of 3:
**26.2x the bytes** in DuckDB (row-group statistics on the sorted timestamp skip most data pages, but every footer is
still read) and 37.9x in pyarrow. Adding the redundant `dt` predicate brings it back to 3 files. With `dt` left as
text, the same join against a DATE promo table opens all 180 files (**28.4x the bytes**) instead of 7, because the
implicit cast stops the join's values being pushed down to the partition list.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. No error, wrong rows

`dt >= '2026-3-1'` is a date to a reader that types `dt` as DATE (DuckDB casts the literal and prunes to March). To a
reader that holds `dt` as text it is a string comparison: `'2026-03-04' >= '2026-3-1'` is false because `'0' < '3'`,
so **0 rows, want 74,400**, with no error, in pyarrow, pandas and DuckDB with text partitions alike. The fast-looking
cell (1 file opened) is the wrong one.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Per reader

DuckDB with typed partitions pruned 14 of 17 queries and never returned a wrong row. The same engine with `dt` left
as text pruned 8, refused 3 (it will not compare VARCHAR with DATE in an IN subquery, nor add an interval to text)
and returned wrong rows once. pyarrow and pandas refuse a DATE literal against their text `dt`, and cannot express a
subquery or join at all.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Over 30 seeds

Which reader prunes, scans, refuses or is wrong - and how many files it opens - is identical in all 30 seeds:
pruning is decided by the shape of the query and the type of the partition column, not by the data.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. The chart

The full grid is `partition_pruning.png` (built by `make_chart.py`). This one shows files opened per reader for the
queries that want the same 2,400 rows.
""")

code("""g = payload["grid"]
qs = ["dt = '2026-03-04'", "py_udf(dt) = ... (Python UDF)", "event_ts within the day AND dt = ...",
      "event_ts within the day (no dt)", "dt = (SELECT max(d) FROM promo_days)"]
readers = ["duckdb", "duckdb-text", "pyarrow"]
cols = {"duckdb": "#5b4bb7", "duckdb-text": "#9aa5f0", "pyarrow": "#7cc4e8"}
fig, ax = plt.subplots(figsize=(9, 3.8))
for j, rd in enumerate(readers):
    vals = [0 if g[q][rd] is None else g[q][rd]["files"] for q in qs]
    ys = np.arange(len(qs)) + (j - 1) * 0.26
    ax.barh(ys, vals, height=0.24, color=cols[rd], label=rd)
    for y, val, q in zip(ys, vals, qs):
        ax.text(val + 2, y, "n/a" if g[q][rd] is None else str(val), va="center", fontsize=8)
ax.set_yticks(range(len(qs)), qs, fontsize=8)
ax.invert_yaxis()
ax.set_xlabel("files opened (of 180) for the same rows", fontsize=9)
ax.set_xlim(0, 200)
ax.legend(fontsize=8, frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Functions on the partition column did not break pruning in DuckDB 1.5 or pyarrow 14; filtering on a data column
  instead of the partition column did (180 files for the same rows as 3).
- The partition column's **type** decides more than the function around it: left as text, joins and subqueries
  against DATE tables scan everything, and an unpadded date literal returns nothing with no error.
- Measure it: count the files a query opens, and keep a redundant `dt` predicate beside every timestamp filter.
""")

md("## 8. Try your own")

code("""# E.QUERIES["dt LIKE '2026-03-0%'"] = {"truth": lambda df: df.dt.str.startswith("2026-03-0"),
#     "sql": "CAST(dt AS VARCHAR) LIKE '2026-03-0%'", "pyarrow": None, "pandas": None}
# x = E.run(7, ["dt LIKE '2026-03-0%'"])
# print({rd: x["queries"]["dt LIKE '2026-03-0%'"][rd] for rd in E.READERS})""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you pick
the queries: `pip install -r requirements.txt && streamlit run app.py`.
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
