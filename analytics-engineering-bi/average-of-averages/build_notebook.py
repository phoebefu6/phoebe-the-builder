"""Generate demo.ipynb.

Plumbing copied from `top-n-with-ties` (Day 237), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. The store chain is fictional; the Berkeley table is
real.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/average-of-averages"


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
from typing import Any, Dict, List, Optional, Tuple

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
# The dashboard total does not match the rows: averaging a rate column

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A fictional chain of 40 stores reports conversion (orders / visits) per store and day. What is conversion overall?
Eleven real readers in DuckDB, SQLite, pandas and NumPy answer from the same table. Then the same question on a real
one: Berkeley graduate admissions, 1973.

1. The engine
2. One month, eleven answers
3. Why: size and rate are related
4. Three worlds, 200 months each
5. The gap is a covariance
6. The answer depends on the grain
7. Month over month
8. A real table where the total row flips the sign
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. `test_explore.py` checks every reader on a hand-built
table with a known answer. The next cell runs everything and takes well under a minute.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[1])""")

md("""
## 2. One month, eleven answers

40,002 orders over 324,123 visits is **12.34%**. `AVG(rate)` says **17.36%**, and so does the `All` row of a pandas
pivot table. Two readers fail differently: SQLite divides two integers and returns **0.00%**, and `np.average` with the
correct weights returns `nan` because closed days have no rate.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Why: size and rate are related

Kiosks take **4.0%** of visits and convert at 24.21%. In a plain average each kiosk-day counts as much as a flagship-day.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Three worlds, 200 months each

If big stores convert worse, `AVG(rate)` reads high by **+5.45 pp** on average; if they convert better, low by
**-5.78 pp**. If size and rate are unrelated the mean gap is **+0.02 pp**, though one month was still off by +0.78 pp.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. The gap is a covariance

`AVG(rate) - SUM/SUM = -cov(visits, rate) / mean(visits)`, exactly. Unequal sizes alone do no harm; unequal sizes
that move with the rate do.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The answer depends on the grain

Every row below is a correct rate. Average them and the "total" is **17.43%** by store, **15.70%** by format and
**12.35%** by day. The day average is close only because the days have similar traffic. `SUM / SUM` is 12.34% at all of
them.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Month over month

A common defence is "it is biased, but the trend is right". Mostly: with the same stores and shifting kiosk traffic the
two totals moved in opposite directions in **15.0%** of month pairs. With traffic held still it was **6.0%**, which is
day-to-day noise. All of those were small moves, none above 0.34 pp.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. A real table where the total row flips the sign

Berkeley, 1973 (Bickel, Hammel and O'Connell, 1975). Women's admission rate is higher in 4 of 6 departments, yet
the pooled total puts women **-14.2 pp** behind, because more women applied to departments that admit few people.
A plain average of departments says **+3.6 pp**; giving both groups the same department mix says **+4.3 pp**. The pooled
figure is the correct overall rate and a poor comparison. This describes the table; it does not prove or rule out bias.
""")

code("""print("\\n".join(section(7)))""")

md("""
## 9. The chart

The two-panel chart is `rate_audit.png` (built by `make_chart.py`). This one shows one month, store by store.
""")

code("""df = make_month(0)
g = df.groupby(["store", "format"])[["visits", "orders"]].sum().reset_index()
fig, ax = plt.subplots(figsize=(8.5, 4))
for f, c in zip(["flagship", "mall", "street", "kiosk"], ["#5b4bb7", "#9aa5f0", "#7cc4e8", "#d9669a"]):
    s = g[g.format == f]
    ax.scatter(s.visits, s.orders / s.visits * 100, color=c, s=40, label=f)
ax.axhline(true_rate(df) * 100, color="#1f2933", lw=1.2, label="SUM / SUM")
ax.axhline(df.rate.mean() * 100, color="#1f2933", lw=1.2, ls="--", label="AVG(rate)")
ax.set_xscale("log")
ax.set_xlabel("visits in the month (log scale)", fontsize=9)
ax.set_ylabel("conversion, %", fontsize=9)
ax.set_title("Many small stores pull the plain average up", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1.0, 0.5))
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Store the numerator and the denominator, not the rate. Compute the rate last, at the grain being shown.
- For "what is our conversion", the answer is `SUM(orders) / SUM(visits)`; multiply by 1.0 where integers divide.
- For "which group does better", a pooled total can point the wrong way. Compare within groups, or give both the same mix.
- To check an existing dashboard, compare its total with `SUM / SUM`; a small gap this month is not a guarantee.
""")

md("## 10. Try your own")

code("""# df = pd.read_csv("your_table.csv").rename(columns={"your_denominator": "visits", "your_numerator": "orders"})
# df["rate"] = df.orders / df.visits.where(df.visits > 0)
# print(true_rate(df), df.rate.mean(), gap_identity(df))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes your own CSV:
`pip install -r requirements.txt && streamlit run app.py`.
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
