"""Generate demo.ipynb.

Plumbing copied from `int-overflow-cast` (Day 221), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(222), seeds 1-30), so on a machine with every reader the notebook reproduces evidence.txt on the
same day (the readers that fill a missing day from today change with the date). Readers that will not start (no
MySQL binary, no embedded PostgreSQL, no node) are skipped, never faked.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/date-parser-ambiguity"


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
# Which day is 03/04/2026? One date string through 17 readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A UK system exports `03/04/2026` meaning 3 April. dateutil, pandas, Node and PostgreSQL's default read it as
4 March; polars and DuckDB's CSV sniffer read it as 3 April; pyarrow and DuckDB's cast refuse it; SQLite and MySQL's
legacy mode return an empty value. Nobody raised an error for a wrong month.

1. The engine
2. Every reader, every string
3. A fictional order file in three layouts
4. Over 30 seeds
5. The chart
6. Try your own

Every reader is real: dateutil, pandas, polars, pyarrow, arrow, SQLite, DuckDB and Node in process, PostgreSQL 16
embedded via `pgserver`, MySQL 5.7 from a temp data directory. On Colab/Binder only the readers that start are run.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Each answer is compared with the readings a person
could defend and classed: as written, MDY (month first), DMY (day first), filled (a partial date completed with
fields nobody wrote), rolled (30 February moved to a real day), misread (a date nobody meant), null or error.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""warnings.simplefilter("ignore")
r = run()
out = write(r)
section = lambda n: out.split(f"\\n{n}) ")[1].split(f"\\n{n + 1}) ")[0].rstrip("\\n")
print(out.splitlines()[0])
print(out.splitlines()[1])""")

md("""
## 2. Every reader, every string

Sixteen strings: ambiguous day/month, ISO, compact, dotted, written-out, two-digit years, partial dates and two
impossible dates. Look at `2026-03-04`: `dayfirst=True` in dateutil and pandas turns a clean ISO date into 3 April,
and Node in New York returns 3 March, because a date-only ISO string is UTC midnight. Look at the partial dates:
dateutil fills the missing day or year from today, so `March 2026` is a different day tomorrow; Node fills a missing
year with 2001; SQLite reads `2026` as a Julian day number from before year 1. `04/03/26` is 26 March 2004 to
MySQL and DuckDB's CSV sniffer, and year 4 to DuckDB's cast.
""")

code("""print("1) " + section(1))""")

md("""
## 3. A fictional order file in three layouts

2,000 fictional 2026 orders (`Generator(222)`), written as UK `dd/mm/yyyy`, US `mm/dd/yyyy` and ISO, then loaded
with each reader's idiomatic whole-column call. Read the UK file with dateutil's default and 723 orders land on
the wrong date, 35.4% of revenue in the wrong month, with no error. pandas reads the same file perfectly here, but
only because the first row is 30 May: it guesses the format from the first value. Node reads the UK file as 723
wrong dates and 1,209 empty ones. Every reader gets the ISO file right except `dateutil dayfirst=True` (723 wrong)
and Node in New York (every date one day early).
""")

code("""print("2) " + section(2))""")

md("""
## 4. Over 30 seeds

The first row of the file is ambiguous in 16 of 30 seeds, and pandas refuses the UK file in exactly those 16: the
same file, same code, loads or fails depending on which order came first. polars has no month-first slash pattern,
so it refuses every US file. dateutil's default is wrong on 665-761 rows of every UK file and never complains.
""")

code("""print("3) " + section(3))""")

md("""
## 5. The chart

The full figure is `date_parser_ambiguity.png` (built by `make_chart.py`). This one counts, per reader, how many of
the 16 strings came back as a date nobody wrote (filled, rolled or misread), with no error.
""")

code("""SILENT = ("filled", "rolled", "misread")
mx = r["matrix"]
tools = list(mx)
sil = [sum(v["outcome"] in SILENT for v in mx[t].values()) for t in tools]
nul = [sum(v["outcome"] == "null" for v in mx[t].values()) for t in tools]
err = [sum(v["outcome"] == "error" for v in mx[t].values()) for t in tools]
fig, ax = plt.subplots(figsize=(9, 5.6))
ax.barh(range(len(tools)), sil, color="#c0392b", label="a date nobody wrote, no error")
ax.barh(range(len(tools)), nul, left=sil, color="#e67e22", label="empty, no error")
ax.barh(range(len(tools)), err, left=[a + b for a, b in zip(sil, nul)], color="#f2c94c", label="refused with an error")
ax.set_yticks(range(len(tools)), tools, fontsize=9)
ax.invert_yaxis()
ax.legend(fontsize=8, frameon=False, loc="lower right")
ax.set_title("Of 16 date strings, what each reader did with the ones it could not read for sure", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- `03/04/2026` has two defensible readings and the readers split 5 month-first, 5 day-first; the rest refuse or
  return empty. None of them flags the ambiguity.
- `dayfirst=True` is not "this file is day-first": dateutil and pandas apply it to ISO strings too.
- Partial dates are completed silently: from today (dateutil), from 1 January 2001 (Node), or as a Julian day (SQLite).
- On a whole file, the dangerous readers are the per-value guessers (dateutil, Node): a UK file loads with about a
  third of its rows in the wrong month. The format-inferring readers (pandas, polars) are safer but their outcome
  depends on the first row.
- Defence that works everywhere: write ISO 8601, read with an explicit format, and refuse a file whose rows do not
  all parse with that one format.
""")

md("## 6. Try your own")

code("""# for e in in_process():
#     print(e.name, probe(e, "12/11/10"))
# d, a = make_orders(np.random.default_rng(7))
# print(scenario(Dateutil(), d, a, "UK dd/mm/yyyy"))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you type
any date string and see every in-process reader's answer: `pip install -r requirements.txt && streamlit run app.py`.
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
