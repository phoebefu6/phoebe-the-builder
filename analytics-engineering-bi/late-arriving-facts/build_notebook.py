"""Generate demo.ipynb.

Plumbing copied from `distinct-count-approx` (Day 242), content written fresh. The engine is EXTRACTED from explore.py
and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. The shop and its feed lags are fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/late-arriving-facts"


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
from datetime import timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
# Last month's number changed: late-arriving facts in a monthly report

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Orders reach the warehouse after they happen. A fictional shop stamps every order with the day it happened and the
day it landed, and each way of producing "the month's number" is run in DuckDB on the same rows. The truth is the sum
of every order once all of them have landed.

1. The engine
2. When is the month's number taken?
3. Who owns the gap?
4. Month-to-date pace against last month
5. The right edge of the daily chart
6. Booking by arrival date instead
7. An incremental loader with a high-water mark
8. After the close
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study
in about ten seconds. On Colab, first run `!pip install duckdb` if it is missing.

The feed lags are assumptions, stated in the first lines of the output: web orders land the same day, store orders
the next day, marketplace orders after three days, and 1.5% of all orders are late corrections.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print("\\n".join(txt.splitlines()[1:5]))""")

md("""
## 2. When is the month's number taken?

A snapshot at month-end is 2.23% short on average and 3.02% short in the worst month, with only one tenth of orders
on the three-day feed. Waiting three days leaves 0.50%. With every order on a three-day feed the month-end snapshot
is 10.37% short. The size also depends on the weekday the month ends on, because weekends sell more.
""")

code('print("\\n".join(section(1)))')

md("""
## 3. Who owns the gap?

At month-end the three-day feed owns 41.8% of the missing revenue. Three days later the slow feeds are in, and the
late corrections own all of it.
""")

code('print("\\n".join(section(2)))')

md("""
## 4. Month-to-date pace against last month

On day 3 the month-to-date figure is 18.05% short. Compared with last month as it stood on its own day 3, the lag
cancels and the pace is right to +0.13 pp. Compared with last month recomputed today, which is what a live query
returns, the pace reads 18.32 pp too low and points the wrong way in 10 of 21 months.
""")

code('print("\\n".join(section(3)))')

md("""
## 5. The right edge of the daily chart

Today's bar holds 68.9% of its final revenue. Read every evening, "the latest 7 days against the 7 before" shows a
fall on 625 of 638 days, although sales truly fell on 321. Leaving out the newest 3 days cuts the gap from -7.73 pp
to -0.59 pp.
""")

code('print("\\n".join(section(4)))')

md("""
## 6. Booking by arrival date instead

Counting each order in the month it arrived never restates. The price is a month total that is off by 0.31% on
average, and the month after a peak inherits part of it: January 2026 reads +0.71%.
""")

code('print("\\n".join(section(5)))')

md("""
## 7. An incremental loader with a high-water mark

A loader that keeps only rows newer than the newest event date it already holds never loads 31.11% of revenue. A
3-day lookback brings that to 1.49%, a 14-day lookback to 0.49%. This gap is permanent: the rows are not late in
the warehouse, they are absent. A lookback that inserts without deleting the window first counts revenue +245.0%.
""")

code('print("\\n".join(section(6)))')

md("""
## 8. After the close

Closed three days after month-end, the number is still restated by more than 0.25% in 20 of 21 months. A month
reaches 99.90% of its final number 18.2 days after it ends, on average. One store file that lands six days late
leaves June 3.92% short at the same close, and a loader with a 3-day lookback never loads 4.81% of that month.
""")

code('print("\\n".join(section(7)))')

md("## 9. The chart")

code("""c = payload["curve"]
k = np.array(c["k"][:31])
fig, ax = plt.subplots(figsize=(8.5, 4.6))
ax.fill_between(k, np.array(c["min"][:31]) * 100, np.array(c["max"][:31]) * 100, color="#9aa5f0", alpha=0.35, lw=0,
                label="range over 21 months")
ax.plot(k, np.array(c["mean"][:31]) * 100, color="#5b4bb7", lw=2, marker="o", ms=3.5, label="mean")
ax.axhline(100, color="#6b7684", lw=0.8)
ax.set_xlabel("days after month-end when the number is taken")
ax.set_ylabel("share of the month's final revenue, %")
ax.set_title("The month is not finished when the month ends", loc="left", fontsize=11)
ax.legend(frameon=False, loc="lower right")
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Measure the arrival lag of each feed, then choose the close day from the restatement you can accept. Here month-end
  plus 3 days is short by 0.50% and plus 7 days by 0.34%.
- Compare a month-to-date figure with last month as it stood on the same day, or leave the newest days out.
- A snapshot can be restated later. A high-water-mark loader without a lookback cannot: its rows never arrive.
- Size the lookback from the longest lag you have seen, including one late file, not from the usual lag.
""")

md("## 10. Try your own")

code("""# mine = connect(make_orders(seed=11, feeds={"web": (0.5, 0), "partner": (0.5, 5)}, late_share=0.03))
# t = close_table(mine, [0, 3, 5, 7])
# print((1 - t.seen / t.final).groupby(t.k).agg(["mean", "max"]))
# print(completeness_by_age(mine, range(8)))
# print(hwm_loader(mine, 5))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes any share
on the slow feed, any lag and any close day: `pip install -r requirements.txt && streamlit run app.py`.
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
