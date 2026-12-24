"""Generate demo.ipynb.

Plumbing copied from `average-of-averages` (Day 238), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. The tickets are fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/median-definition"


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
import math
import platform
import sqlite3
import statistics
from typing import Any, Dict, List, Tuple

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc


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
# Two tools, two medians: what "the 95th percentile" means in ten readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Twelve fictional support tickets, one question: what are the median, the p90 and the p95? DuckDB, SQLite, pandas,
polars, Arrow and the Python standard library answer from the same numbers and do not agree.

1. The engine
2. Twelve tickets, ten readers
3. Functions named median
4. The nine textbook definitions
5. Odd and even row counts
6. Definition gap against sampling noise
7. What a p95 promises about the next ticket
8. The decision: which teams meet the target?
9. Columns where size does not help
10. The chart
11. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study,
in about ten seconds. On Colab, first run `!pip install duckdb polars` if they are missing; other versions may give
slightly different answers.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[1])""")

md("""
## 2. Twelve tickets, ten readers

The median is 24, 31 or 38 hours. The p95 runs from **60.00** (polars) to **107.25** (`statistics.quantiles`), and
that last figure is above the longest ticket in the data, 95 hours: its default method extrapolates.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Functions named median

`median()` and the 50% quantile of the *same library* can differ. polars says 31.00 and 38.00, because `quantile`
defaults to the nearest row. DuckDB says 31.00 and 24.00, because `quantile` is the discrete version.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. The nine textbook definitions

Hyndman and Fan (1996) catalogued nine. Types 1 to 3 return a value that is in the data (type 2 averages two at a
tie); types 4 to 9 draw a line between neighbours and differ in where they put the points.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Odd and even row counts

Types 2 and 5 to 9 always return the usual median. Types 1, 3 and 4 miss it whenever the row count is even, and type 4
misses it when the count is odd too. The last line is a defect: NumPy 1.26.4 breaks type 3's exact ties toward the wrong
neighbour, so this notebook computes type 3 from the definition.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Definition gap against sampling noise

At n = 20 the nine p95s span **26.98%** of the true value; at n = 1,000 they span **0.48%**. The sampling noise is
larger than the gap in every row. The difference is that noise averages out over many teams and a definition does not.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. What a p95 promises about the next ticket

"95% of tickets finish within this time" should leave 5% above it. With 20 tickets, type 7 (the pandas and NumPy
default) leaves **9.04%** above, and type 6 leaves **4.88%**. With 1,000 tickets they are 5.10% and 5.01%.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The decision: which teams meet the target?

200 fictional teams, target "p95 at most 90 hours". With 20 tickets each, 103 teams truly meet it. pandas passes
**142**, the `LIMIT 1 OFFSET` query passes **78**, and the readers disagree on **69** teams. With 1,000 tickets each
they disagree on 6.
""")

code("""print("\\n".join(section(7)))""")

md("""
## 9. Columns where size does not help

Half quick fixes near 4 hours, half site visits near 50: the median falls in the empty middle. With 100,000 tickets it
is still anything from 6.24 to 33.51 hours. Two more traps: NaN is a large number to DuckDB and polars but missing to
pandas, and DuckDB's median of two DECIMAL values stays in the column's decimals.
""")

code("""print("\\n".join(section(8)))""")

md("""
## 10. The chart

The two-panel chart is `quantile_audit.png` (built by `make_chart.py`). This one shows the gap by
column size: it peaks near 20 rows for a p95 and 100 for a p99, where the answer hangs on the last two rows, then closes.
""")

code("""fig, ax = plt.subplots(figsize=(8.5, 4))
for p, c in (("0.5", "#7cc4e8"), ("0.95", "#5b4bb7"), ("0.99", "#d9669a")):
    by = payload["size"][p]
    ax.plot(list(by), [r["spread"] * 100 for r in by.values()], "o-", color=c, label=f"p{float(p) * 100:.0f}")
ax.set_xscale("log")
ax.set_xlabel("tickets in the column (log scale)", fontsize=9)
ax.set_ylabel("highest minus lowest of nine types,\\n% of the true value", fontsize=9)
ax.set_title("The definition matters most in small groups and far tails", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=9)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Write the definition next to the target, for example "p95, linear interpolation (type 7)", and use it in every tool.
- `PERCENTILE_CONT` interpolates and `PERCENTILE_DISC` returns a real row. Pick on purpose; do not mix them.
- In small groups, do not rank or reward on a p95. Show the count, or count the tickets over the limit instead.
- When the middle of the data is empty, no median describes it. Report the two groups.
""")

md("## 11. Try your own")

code("""# mine = [3.5, 8, 9, 12, 20, 41]
# print({READERS[k]: round(v, 2) for k, v in read_all(mine, 0.95).items()})
# print(by_type(mine, 0.95))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes your own
numbers: `pip install -r requirements.txt && streamlit run app.py`.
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
