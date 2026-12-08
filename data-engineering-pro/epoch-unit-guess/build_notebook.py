"""Generate demo.ipynb.

Plumbing copied from `date-parser-ambiguity` (Day 222), content written fresh. The engine is EXTRACTED from
explore.py and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this
module, and an import-time write would replace the executed notebook with a blank one.

Seeded (Generator(223), seeds 1-30), so on a machine with every reader the notebook reproduces evidence.txt.
Readers that will not start (no MySQL binary, no embedded PostgreSQL, no node) are skipped, never faked.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/epoch-unit-guess"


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
import io
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

import matplotlib.dates as mdates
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
# The timestamp says 1970: one instant in four epoch units through 15 readers and 8 guessing rules

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

An epoch timestamp is an integer with no unit written on it. `1796688000` is 8 December 2026 in seconds;
pandas' default reads it as nanoseconds and returns 1 January 1970. So people paste a rule that guesses the unit
from the size of the number. This notebook measures where those rules are wrong.

1. The engine
2. One instant, four units, each reader's default
3. Eight guessing rules, every day from 1900 to 2200
4. A fictional customer table
5. Over 30 seeds
6. The chart
7. Try your own

Every reader is real: Python, pandas, polars, arrow, SQLite, DuckDB and Node in process, PostgreSQL 16 embedded via
`pgserver`, MySQL 5.7 from a temp data directory. On Colab/Binder only the readers that start are run.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Every answer is turned into nanoseconds since the
epoch and compared with the instant that was written: right, too early, too late, null, not converted or error.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""warnings.simplefilter("ignore")
r = run()
out = write(r)
section = lambda n: out.split(f"\\n{n}) ")[1].split(f"\\n{n + 1}) ")[0].rstrip("\\n")
print(out.splitlines()[0])""")

md("""
## 2. One instant, four units, each reader's default

The same instant written as seconds, ms, us and ns, passed to each reader with no unit argument. Written as
seconds, 5 of 15 readers return a date in January 1970 (pandas `to_datetime`, polars `cast`, Node, DuckDB
`epoch_ms` and `make_timestamp`). Written as ms, DuckDB and PostgreSQL `to_timestamp` return year 58904 with no
error. polars has two defaults: `from_epoch` assumes seconds, `cast(pl.Datetime)` assumes microseconds.
The second instant, 15 June 1970, is where the guessers fail: `arrow.get` reads the ms value as seconds and
returns the year 2421.
""")

code("""print("1) " + section(1))""")

md("""
## 3. Eight guessing rules, every day from 1900 to 2200

Five hand-rolled rules and three that ship in libraries (`arrow.get`, `pandas.read_json`, SQLite's `'auto'`
modifier). Each day is written in each unit and read back. The magnitude rule (`< 1e11` is seconds) returns a
wrong instant for every ms date from 1966-11-01 to 1973-03-03. The digit-count rule is wrong from 1969-09-08 to
1970-04-26. No rule is wrong on a seconds column, and no rule that returns an answer for every value is right on
every ms date: a small ms number and a seconds number are the same integer.
""")

code("""print("2) " + section(2))""")

md("""
## 4. A fictional customer table

3,000 fictional customers (`Generator(223)`). Sign-up times in 2024-2026 are read right by every rule in every
unit, except where a rule refuses the unit outright (SQLite `'auto'` knows only seconds; `arrow.get` refuses ns).
Dates of birth stored as ms are different: the magnitude rule returns 253 wrong dates with no error, the
digit-count rule 28, and `pandas.read_json` leaves the whole column as integers. Deciding once per column from the
median fixes this table (3,000 right) and fails the cohort born 1970-1972 (2,999 wrong).
""")

code("""print("3) " + section(3))""")

md("""
## 5. Over 30 seeds

The magnitude rule gets 246-295 of 3,000 dates of birth wrong in every seed. `pandas.read_json` left the
1970-1972 cohort as integers in 29 of 30 seeds: the ones where at least one customer was born on 1 January 1970
(value 0). In the one seed with no such customer it read all 3,000 right.
""")

code("""print("4) " + out.split("\\n4) ")[1].rstrip("\\n"))""")

md("""
## 6. The chart

The full figure is `epoch_unit_guess.png` (built by `make_chart.py`). This one zooms on 1960-1980 for values
written as ms: green is the right instant, red a wrong instant with no error, yellow refused or left as a number.
""")

code("""COL = {"right": "#b9dcc3", "wrong": "#c0392b", "refused": "#f2c94c"}
names = list(r["sweep"])
fig, ax = plt.subplots(figsize=(9, 4.2))
for i, name in enumerate(names):
    for a, b, o in r["sweep"][name]["ms"]:
        x0 = mdates.date2num(dt.date.fromisoformat(a))
        x1 = mdates.date2num(dt.date.fromisoformat(b)) + 1
        ax.barh(i, x1 - x0, left=x0, height=0.7, color=COL[o], linewidth=0)
ax.set_xlim(mdates.date2num(dt.date(1960, 1, 1)), mdates.date2num(dt.date(1980, 1, 1)))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_yticks(range(len(names)), names, fontsize=9)
ax.invert_yaxis()
ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in COL.values()],
          ["right", "wrong, no error", "refused"], fontsize=8, frameon=False, ncol=3, loc="upper center",
          bbox_to_anchor=(0.5, -0.1))
fig.suptitle("A date written as epoch ms: what each guessing rule reads, 1960 to 1980", x=0.01, ha="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- A reader's default unit is a property of the function, not of your data: pandas `to_datetime` assumes ns,
  polars `from_epoch` s, polars `cast` us, Node ms. A too-fine assumption says 1970; a too-coarse one says year
  58904 or raises.
- Guessing rules work for today's timestamps and fail around 1970, which is where dates of birth, founding dates
  and contract start dates live.
- Rules that never refuse are the ones that return wrong dates. The rule that is never wrong on anything after
  February 1970 (`lands in 2000-2100`) refuses every date of birth before 2000.
- One decision per column is better than one per value, and still wrong for a column that sits inside the bad range.
- Defence that works everywhere: put the unit in the column name or schema, pass it explicitly, and check the
  result lands in the range you expect.
""")

md("## 7. Try your own")

code("""# v = 45792000000  # 15 June 1971 in ms
# for rule in rules():
#     got = attempt(lambda: rule.read(v))
#     print(rule.name, show(got, got) if isinstance(got, int) else got)
# print(sweep(Rule("mine", "", lambda v: "s" if abs(v) < 5e10 else "ms"), "ms"))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you type
any epoch integer and see every rule's and reader's answer: `pip install -r requirements.txt && streamlit run app.py`.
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
