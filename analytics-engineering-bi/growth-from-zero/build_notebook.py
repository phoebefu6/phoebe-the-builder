"""Generate demo.ipynb.

Plumbing copied from `date-bucketing` (Day 240), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. The portfolio is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/growth-from-zero"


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
import warnings
from typing import Any, Callable, Dict, List, Tuple

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import polars as pl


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
# Growth is infinite: percent change from a zero or negative base

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A growth column is easy until the base is zero or negative. Six conventions and seven real readers (Python, NumPy,
pandas, polars, DuckDB, SQLite with REAL and with INTEGER columns) answer for the same changes, then a fictional
portfolio of 300 product lines shows what the choice does to a headline, a filter and a top 10.

1. The engine
2. Eight changes, seven readers
3. Eight changes, six conventions
4. Does the growth column point the right way?
5. The headline average
6. The filter "grew by more than 20%"
7. The ten fastest-growing lines
8. Which convention did the report use?
9. What the midpoint formula costs
10. The chart
11. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study,
in about a second. On Colab, first run `!pip install duckdb polars` if they are missing; other versions may give
slightly different answers.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[1])""")

md("""
## 2. Eight changes, seven readers

Each reader computes `(new - old) / old`. From a base of zero, Python raises ZeroDivisionError, four readers return
+inf, and SQLite returns NULL. With INTEGER columns SQLite also truncates: 40 to 50 is +0.0%.
""")

code('print("\\n".join(section(1)))')

md("""
## 3. Eight changes, six conventions

A loss that shrinks from -20 to -10 is -50.0% under the usual formula and +50.0% with an absolute base. A loss that
doubles to -40 is +100.0%.
""")

code('print("\\n".join(section(2)))')

md("""
## 4. Does the growth column point the right way?

300 fictional product lines. The usual formula has the wrong sign on 56 of 56 loss-making lines. Filling blanks with
zero keeps those 56 and also prints 0% for the 37 new lines. Blanking every base at or below zero gives no answer for
102 lines.
""")

code('print("\\n".join(section(3)))')

md("""
## 5. The headline average

Total profit grew +18.0%. The average of the per-line growth column is +inf, NaN, +937.3%, +931.9% or +793.6%
depending on the reader. The 18 lines with a base under $200 hold 0.031% of last year's profit; without them the
+937.3% is -0.1%.
""")

code('print("\\n".join(section(4)))')

md("""
## 6. The filter "grew by more than 20%"

121 lines truly rose that much. pandas passes 120, of which 22 are losses that got deeper, and misses 23 risers.
polars and DuckDB pass 129: they sort NaN above every number, so the 9 dormant lines pass too. SQLite drops the new
lines and passes 83; with INTEGER columns it passes 21.
""")

code('print("\\n".join(section(5)))')

md("""
## 7. The ten fastest-growing lines

Ranked by the usual formula, 37 new lines tie at +inf, so the top 10 is the first ten of them in row order and shares
no line with the top 10 by dollars.
""")

code('print("\\n".join(section(6)))')

md("""
## 8. Which convention did the report use?

Given a report's old, new and growth columns, list the conventions that reproduce it. On lines with a normal positive
base, 5 fit. The report gives itself away only on a loss-making line and a new line.
""")

code('print("\\n".join(section(7)))')

md("""
## 9. What the midpoint formula costs

It always has the right sign and is never blank. It also prints +200.0% for every new line, whether the line earned
2,146 or 197,680.
""")

code('print("\\n".join(section(8)))')

md("## 10. The chart")

code("""p = portfolio(SEED)
loss = p[p["kind"] == "loss"]
x = (loss["new"] - loss["old"]) / 1000
fig, ax = plt.subplots(figsize=(8.5, 5))
ax.scatter(x, convention("classic", loss["old"], loss["new"]) * 100, color="#d9669a", label="(new - old) / old")
ax.scatter(x, convention("abs_base", loss["old"], loss["new"]) * 100, color="#5b4bb7", marker="s", label="(new - old) / |old|")
ax.axhline(0, color="#6b7684", lw=0.8)
ax.axvline(0, color="#6b7684", lw=0.8)
ax.set_xlabel("real change in profit, thousands of dollars")
ax.set_ylabel("growth the report prints, %")
ax.set_title("Loss-making lines: the usual formula points the wrong way", loc="left", fontsize=11)
ax.legend(frameon=False, fontsize=9)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Decide what a zero or negative base prints before the report is built, and print it next to the column.
- Use the absolute base for the sign. Show new lines as "new", not as a percentage.
- Headline growth is the growth of the total, never the average of a growth column.
- Rank and filter on the dollar change when bases can be tiny, zero or negative.
""")

md("## 11. Try your own")

code("""# print({READERS[k]: show(v) for k, v in read_pair(-5, 12).items()})
# print({c: show(float(convention(c, [-5], [12])[0])) for c in CONVENTIONS})
# mine = portfolio(seed=11, lines=500)
# print(verdicts(convention("classic", mine["old"], mine["new"]), mine["old"], mine["new"]))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes any two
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
