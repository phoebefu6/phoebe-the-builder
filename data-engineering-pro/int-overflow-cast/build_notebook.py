"""Generate demo.ipynb.

Plumbing copied from `sql-identifier-quoting` (Day 220), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(221), seeds 1-30), so on a machine with every tool the notebook reproduces evidence.txt.
Tools that will not start (no MySQL binary, no embedded PostgreSQL, no node) are skipped, never faked.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/int-overflow-cast"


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

import ctypes
import json
import math
import os
import platform
import shutil
import struct
import subprocess
import tempfile
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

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
# The count went negative: one out-of-range integer through 16 tools

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Put 2,147,483,648 into an int32 column. numpy and pandas give back -2,147,483,648, MySQL in its legacy mode gives
2,147,483,647, polars with `strict=False` gives null, and PostgreSQL, DuckDB and pyarrow refuse it. Same value,
same type, four different answers, and three of them arrive with no error.

1. The engine
2. Every tool, every operation
3. How many tools stay silent, per operation
4. What came back
5. A year of page views for 300 sites
6. Over 30 seeds
7. The chart
8. Try your own

Every tool is real: numpy, pandas, pyarrow, polars, ctypes, struct, Node typed arrays, SQLite and DuckDB in
process, PostgreSQL 16 embedded via `pgserver`, MySQL 5.7 from a temp data directory. On Colab/Binder only the
tools that start are run.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Every answer is compared with Python's exact integer
and classed: exact, wrap (two's complement: the bits kept, the sign can flip), saturate (clamped to the limit),
null, float, invented (an integer made up for NaN), error, or n/a (the tool has no such type or operation).
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = run()
out = lines(r)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print("\\n".join(out[:2]))""")

md("""
## 2. Every tool, every operation

Thirteen operations, each on a value one step past the type's limit: store it, add one, sum, running total. Loading
(store) is where the tools disagree most. Arithmetic is where even the careful ones go quiet: pyarrow refuses an
out-of-range cast and then wraps `int32 max + 1` without a word, unless you call the `_checked` kernel.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. How many tools stay silent, per operation

A silent outcome is a wrong number (wrap, saturate, invented, float) or a null, with no error. Summing an int32
column past 2^31 is the safest operation here: every tool widens the result except polars, which keeps Int32 and
wraps. Summing int64 past 2^63 is the least safe: every dataframe library wraps, even `pyarrow checked`, because
`pc.sum` has no checked variant.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. What came back

The values behind each cell. MySQL strict mode refuses -1 into `INT UNSIGNED`, yet `CAST(-1 AS UNSIGNED)` in the
same session wraps to 18,446,744,073,709,551,615. numpy turns NaN into 0 with only a warning. Float-to-int results
are hardware-specific: these were measured on Apple Silicon (arm64), where the conversion saturates.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. A year of page views for 300 sites

Daily page views fit comfortably in int32; a year of them does not for 67 of the 300 fictional sites
(`Generator(221)`). Three things a pipeline does with them: the annual total, the running total, and loading the
totals into a summary table whose column is `INT`. polars wraps the annual total for all 67 and its running total
goes negative (median day 274, in October). pyarrow gets the total right and the running total wrong. On load,
numpy, pandas, ctypes and Node wrap the 67; MySQL's legacy mode clamps them; PostgreSQL, DuckDB, MySQL strict,
pyarrow, polars and pandas nullable refuse the whole load, all 300 rows, because of the 67.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Over 30 seeds

Between 29 and 65 sites pass the limit in each seeded year; every silent tool is wrong on exactly those sites.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. The chart

The full figure is `int_overflow_cast.png` (built by `make_chart.py`). This one counts, per tool, how many of the
13 operations gave a wrong answer with no error.
""")

code("""SILENT_KINDS = ("wrap", "saturate", "invented", "float", "null")
mx = r["matrix"]
tools = list(mx)
sil = [sum(v["outcome"] in SILENT_KINDS for v in mx[t].values()) for t in tools]
err = [sum(v["outcome"] == "error" for v in mx[t].values()) for t in tools]
fig, ax = plt.subplots(figsize=(9, 5.2))
ax.barh(range(len(tools)), sil, color="#c0392b", label="wrong answer, no error")
ax.barh(range(len(tools)), err, left=sil, color="#f2c94c", label="refused with an error")
ax.set_yticks(range(len(tools)), tools, fontsize=9)
ax.invert_yaxis()
ax.legend(fontsize=8, frameon=False, loc="lower right")
ax.set_title("Of 13 out-of-range operations, how many each tool got silently wrong", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Loading an out-of-range integer: numpy, pandas, ctypes and Node wrap; MySQL's legacy mode clamps; polars
  `strict=False` gives null; PostgreSQL, DuckDB, pyarrow, polars and pandas nullable types refuse.
- Arithmetic is quieter than loading: pyarrow and polars refuse a bad cast, then wrap `max + 1`.
- polars keeps Int32 for a sum and a running total, so a year of daily counts can come back negative.
- A refused load is all-or-nothing in SQL and in columnar casts: 67 overflowing rows stopped all 300.
- Defence that works everywhere: count in int64 from the start, and add a range check before every narrowing
  cast, because only some tools will do it for you.
""")

md("## 8. Try your own")

code("""# e = Numpy()                     # or Pandas(), Polars(), Arrow(checked=True), DuckDB(), SQLite() ...
# print(probe(e, "store", "int32", 3_000_000_000))
# print(probe(e, "add", "int64", 2**63 - 1))
# print(probe(e, "cumsum", "int32", [2**30] * 3))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you type
a value and pick a type and an operation: `pip install -r requirements.txt && streamlit run app.py`.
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
