"""Generate demo.ipynb.

Plumbing copied from `partition-pruning` (Day 229), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(230)), so sections 1-5 reproduce evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/small-files-problem"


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
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import duckdb
except ImportError:  # Colab / Binder
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "duckdb"], check=True)
    import duckdb
import matplotlib.pyplot as plt
import numpy as np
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
# The table is two million files: what a small file costs, and when compaction pays

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

One fictional day of 1,000,000 events is written, in arrival order the way a streaming sink lands it, as 1, 8, 64,
512 and 4,096 Parquet files. Three queries - a one-column `SUM`, one hour by `event_ts`, one customer - go through
**DuckDB** and **pyarrow.dataset**, both reading through one counting filesystem that records every file opened,
every separate read call (what becomes a ranged GET on an object store) and every byte. Money and remote latency are
a **model** on top of those counts, with every price and latency written down so it can be attacked line by line.

1. The engine
2. Counted reads
3. Two reads per file, and the disk it costs
4. What it would cost remotely
5. When compaction pays
6. Over-compaction
7. The chart
8. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The readers are the real libraries. The counting
filesystem keeps its `count://` prefix when DuckDB asks for a path back, or DuckDB re-opens the files natively and
nothing is counted - a test proves both readers open all 64 files of a 64-file table. This cell takes a couple of
minutes: it writes every layout for 11 seeds.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. Counted reads

Every answer is correct in every layout and both readers - small files are a cost problem, never a correctness one.
The cost shows in the columns: the same `SUM(amount)` opens 8 files with 16 read calls, or 4,096 files with 8,192.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Two reads per file, and the disk it costs

DuckDB makes **2 read calls per file** - the footer, then the column chunk - however few rows the file holds
(pyarrow the same, plus one for the schema).
So request count is set by the file count, not the data. Small files are also bigger in total: 4,096 files take
**1.59x the bytes on disk** of 8 files (each repeats its schema and footer and compresses a shorter run). One file
with a single row group is the smallest (0.72x), because dictionary pages are written once.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. What it would cost remotely

A model, not a bill: one GET per counted read call at the S3 Standard list price, requests in waves of 16 at 30 ms
to first byte. At 2,000 queries a day, the full query on 4,096 files is **$2,410.31 a year** in GET requests and
~15.7 s per query, against $8.32 and under 0.1 s for 8 files. The same 2 calls per file put a 2,000,000-file table at
**$1.61 and 2.1 h per full query** before a byte of data is streamed - which is why that table times out rather than
merely costing money.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. When compaction pays

Compaction reads every small file once - **exactly the 8,192 calls of one full query** - and writes 8 files. So in
request money it **pays back after 2 queries**. The break-even is not the hard question; how often to compact a table
that keeps receiving small files is, and the answer is "more often than you would guess", because each compaction
costs one query.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Over-compaction

The fix has its own failure. Compacted to one file with **one row group**, the hour query reads **5.7x the bytes**
of the same file with 8 row groups, because one row group has one min/max for `event_ts` and nothing can be skipped.
And small files lose here too: the hour query reads 6.4-12.5x the bytes on 4,096 files that it reads on 8 over 10
seeds, because every footer is fetched before any file is skipped.
""")

code("""print("\\n".join(section(5)))""")

md("""
Local wall time on an SSD agrees in direction (4,096 files is about an order of magnitude slower than 8 in DuckDB) but is not
reproducible to the character, so it is printed and never asserted:
""")

code("""print("\\n".join(section(6)))""")

md("""
## 7. The chart

The full two-panel chart is `small_files.png` (built by `make_chart.py`). This one shows the modelled yearly GET
bill against file count, for the same 1,000,000 rows.
""")

code("""lay = payload["layouts"]
names = [k for k in lay if not k.startswith("1 file")]
usd = [lay[k]["q"]["SUM(amount) (one column)"]["duckdb"]["remote"]["usd"] * 2000 * 365 for k in names]
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.bar(names, usd, color=["#5b4bb7", "#5b4bb7", "#9aa5f0", "#7cc4e8"])
for i, v in enumerate(usd):
    ax.text(i, v * 1.02, f"${v:,.0f}", ha="center", fontsize=9)
ax.set_ylabel("GET requests, USD a year (model)", fontsize=9)
ax.set_title("Same rows, 2,000 full queries a day", loc="left", fontsize=10)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Each file costs about two reads whatever it holds, so requests, cost and remote latency follow the file count.
- Compaction costs one full query's reads and pays back after 2 queries; the real decision is cadence.
- Compact to a sensible number of row groups, not to one: a single row group gives up time-range skipping.
""")

md("## 8. Try your own")

code("""# a = {**E.ASSUMPTIONS, "first_byte_ms": 80.0, "parallel_requests": 64}
# m = payload["layouts"]["4,096 files"]["q"]["SUM(amount) (one column)"]["duckdb"]
# print(E.remote_model(m["calls"], m["bytes"], 4096, a))
# E.LAYOUTS["16,384 files"] = (16384, E.ROWS); x = E.run(7, ["16,384 files"], timing=False)""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you pick
layouts and change the latency and query-volume assumptions: `pip install -r requirements.txt && streamlit run app.py`.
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
