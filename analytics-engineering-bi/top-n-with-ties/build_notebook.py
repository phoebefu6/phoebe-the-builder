"""Generate demo.ipynb.

Plumbing copied from `segment-mover` (Day 236), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Sections 1-4 are deterministic and reproduce evidence.txt to the character; sections 5-6 measure run-to-run
nondeterminism, so their counts move between runs by design. The sales team is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/top-n-with-ties"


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
import platform
from typing import Any, Dict, List, Optional, Tuple

import sqlite3

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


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
# The top 10 has 12 rows: eight readers of "top N" on a table with ties

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A fictional sales team of 200 reps; deals per month are counts, so ties are normal. A bonus goes to "the top 10 by
deals". Eight real readers answer that: DuckDB and SQLite through SQL (`LIMIT`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`,
and `LIMIT` with a tiebreak) and pandas (`nlargest`, `sort_values().head`). Nothing is modelled: every answer is
what the engine returned.

1. The engine
2. One month
3. Rows returned, 200 months
4. Reload the same rows in another order
5. The metric's grain
6. Same query, same table, 30 runs
7. Paging a tied leaderboard
8. The chart
9. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. `test_explore.py` checks every reader on a hand-built
table with a known tie. Section 1 below takes about a minute: it runs 16,000 small queries and two on a million rows.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[1])""")

md("""
## 2. One month

Ten seats, five reps clearly above the cut and **7 tied** on 19 deals for the last 5 seats. `RANK() <= 10` returns
**12 rows**; `DENSE_RANK() <= 10` returns **100 rows**, half the team, because it counts distinct deal totals, not people.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Rows returned, 200 months

`RANK` averages **12.78** rows for a top 10 and reached **21**; `DENSE_RANK` averages **99.14**. Every `LIMIT`-style
reader returns exactly 10, which is why nobody notices it is choosing.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Reload the same rows in another order

No number changed, only the order rows were loaded in (a re-ingest, a new partitioning, a vacuum). In **83.0%** of
months the five order-dependent readers paid a different set of reps, and the four of them that read one file in the
same order agreed on the same 10 in only **18.0%** of months. `RANK`, `DENSE_RANK` and the tiebreak never moved.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. The metric's grain

Ties come from coarse metrics. Ranked by deals, 10th place is split by a tie in **83.0%** of months; by revenue rounded
to $1k in **23.0%**; by revenue to the cent in **0.0%**.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Same query, same table, 30 runs

Nothing reloaded at all. With DuckDB's default threads the same `ORDER BY score DESC LIMIT 100` over a million rows
came back as different sets across 30 runs (the evidence run saw **17**); on one thread it was stable. Counts in
sections 6 and 7 vary between runs, which is the point.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Paging a tied leaderboard

Twenty pages of 100 with `LIMIT/OFFSET`, as a BI table or an API pages. Without a tiebreak each page is a separate
query that resolves the tie its own way: the evidence run showed **778** repeats on 8 threads and **762** on one
thread, and the same number of rows that beat the cut never appeared on any page. A unique tiebreak gives 0.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The chart

The two-panel chart is `tie_audit.png` (built by `make_chart.py`). This one shows rows returned per reader per month.
""")

code("""fig, ax = plt.subplots(figsize=(8.5, 3.6))
keys = ["duck_limit", "duck_rank", "duck_dense_rank"]
cols = ["#d9669a", "#5b4bb7", "#7cc4e8"]
for k, c in zip(keys, cols):
    ax.plot(payload["rows"][k], color=c, lw=1.2, label=METHODS[k].split("  ")[1])
ax.set_yscale("log")
ax.set_xlabel("fictional month", fontsize=9)
ax.set_ylabel("rows returned for 'top 10'", fontsize=9)
ax.set_title("LIMIT always says 10; RANK and DENSE_RANK say how many really qualify", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Decide the tie rule in the business, then write it in the query: pay everyone tied (`RANK`) or add a tiebreak you
  can defend. `LIMIT` alone hands the decision to row order.
- `DENSE_RANK <= N` is almost never "top N people": it returned 99.14 rows on average for a top 10.
- Coarse metrics tie at the cut most months (83.0% for deal counts); finer grain removes most ties, not all.
- Every `ORDER BY ... LIMIT/OFFSET` page needs a unique key last in the sort, or rows repeat and others never show.
""")

md("## 9. Try your own")

code("""# df = pd.read_csv("your_leaderboard.csv").rename(columns={"your_metric": "deals", "your_id": "rep_id"})
# print(split_board(df, 10))
# for k in METHODS: print(METHODS[k], len(top_n(df, k)))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you pick N and
the metric's grain: `pip install -r requirements.txt && streamlit run app.py`.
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
