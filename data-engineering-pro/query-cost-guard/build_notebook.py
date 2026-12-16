"""Generate demo.ipynb.

Plumbing copied from `small-files-problem` (Day 230), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(231)), so sections 1-6 reproduce evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/query-cost-guard"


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
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

try:
    import duckdb
    import sqlglot
except ImportError:  # Colab / Binder
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "duckdb", "sqlglot"], check=True)
    import duckdb
    import sqlglot
import matplotlib.pyplot as plt
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from fsspec.implementations.local import LocalFileSystem
from sqlglot import exp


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
# One query scanned four terabytes: what a pre-flight cost guard can and cannot see

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Twenty-one queries hit one partitioned events table. Seven guards judge each one **before it runs**: three style rules,
the size of the table, the planner's row estimate, the plan combined with the Parquet footers, and that plus a rule
about join keys. Then every query runs through a filesystem that counts the bytes it really reads. Dollars are a
**model**: the fictional table is scaled to 4 TB and billed at $5 per TB, against a $2 budget per query.

1. The engine
2. Predicted against really read
3. The scoreboard
4. Who each guard got wrong
5. Where the estimate is loose
6. Runaway joins
7. Other budgets, other seeds
8. The chart
9. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The plans are DuckDB's own `EXPLAIN`, the column sizes come
from the Parquet footers, and no guard touches a data page. This cell runs 11 seeds and takes about a minute.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[2])""")

md("""
## 2. Predicted against really read

`plan` adds up the column chunks each scan names, in the partitions its file filter keeps. Where nothing is skipped at
run time it lands **within a cent** of what was read. Look at *AND/OR without brackets*: it filters on `dt`, and still
reads **$18.44**, because `dt = X AND status = Y OR amount > 900` is true for rows on any day.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. The scoreboard

Eight queries are over budget, worth **$144.59** a run. Banning `SELECT *` lets **$109.89** of that through; requiring a
`dt` filter lets $36.16 through. Table size and `EXPLAIN` rows miss no money, but refuse 11 and 8 of the 11 harmless
queries. The plan guard misses none of the money and refuses 3 harmless ones.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Who each guard got wrong
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Where the estimate is loose

The plan estimate is an upper bound. `LIMIT`, row-group min/max and filters pushed in from a join all act at run time,
so the plan cannot credit them: the `LIMIT 10` peek is over-called **150.6x**. These are the three false refusals.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Runaway joins: rows, not bytes

The class that should be refused rather than billed. The one-day cross join scans **$0.03** and builds **19,669,225 rows**
from 8,870. No byte budget will ever see it. The planner expects the cross join, but for the self-join it expects 599,040
rows and gets 18,659,541 - **31x under**. A rule that needs no statistics catches both: refuse a join where neither side
is matched on a declared unique key. Its price is one harmless query, *same-day repeat buyers*.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Other budgets, other seeds

The $2 line is not doing the work: the plan guard misses nothing at any of five budgets, and all 10 seeds give the same
verdict for every guard on every query.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The chart

The full two-panel chart is `query_cost_guard.png` (built by `make_chart.py`). This one shows the over-budget spend each
guard would have let through.
""")

code("""sc = payload["score"]
vals = [s["let_through_usd"] for s in sc.values()]
fig, ax = plt.subplots(figsize=(8.5, 3.6))
ax.barh(list(sc), vals, color="#5b4bb7")
for i, v in enumerate(vals):
    ax.text(v + 1.5, i, f"${v:,.2f}", va="center", fontsize=9)
ax.invert_yaxis()
ax.set_xlim(0, 130)
ax.set_xlabel(f"USD let through, of ${payload['over_usd']:.2f} over budget (model)", fontsize=9)
ax.set_title("Style rules let the money through", loc="left", fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Guard on the plan and the footers, not on the SQL style: it missed no over-budget query at any budget or seed.
- It is an upper bound, so give it an override for `LIMIT`, min/max skipping and join-filtered scans.
- Bytes say nothing about a runaway join. Refuse those on join keys, or cap rows and time at run time.
""")

md("## 9. Try your own")

code("""# root = tempfile.mkdtemp(); write_tables(root)
# sql = "SELECT status, max(payload) FROM events WHERE dt >= DATE '2026-02-01' GROUP BY status"
# print(judge(connect(root), sql, footers(root)))   # before it runs
# print(measure(root, sql))                         # what it really read""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you change the
budget and judge your own SQL: `pip install -r requirements.txt && streamlit run app.py`.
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
