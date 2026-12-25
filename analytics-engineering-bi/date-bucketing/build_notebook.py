"""Generate demo.ipynb.

Plumbing copied from `median-definition` (Day 239), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. The shop is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/date-bucketing"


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
import platform
import sqlite3
from typing import Any, Dict, List, Tuple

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
# The month totals moved overnight: what "the week" means in fifteen readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Four years of dates, one question: which week is this day in? DuckDB, SQLite, pandas, polars and the Python standard
library answer for the same days and do not agree. Then a fictional shop that sells the same amount every week shows
what the disagreement does to a weekly chart and to month totals.

1. The engine
2. Six days at the turn of two years
3. Which days end up together
4. The day number of a Sunday
5. A weekly chart around New Year
6. The year with 53 weeks
7. Month totals from a weekly table
8. The totals moved overnight
9. Does the week start change the story?
10. Joining on the week label
11. The chart
12. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study,
in a few seconds. On Colab, first run `!pip install duckdb polars` if they are missing; other versions may give
slightly different answers.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[1])""")

md("""
## 2. Six days at the turn of two years

Friday 1 January 2027 gets six different names. By the ISO rule it is in week 53 of **2026**. Three readers that glue
the calendar year to the ISO week number call it `2027-W53`, a week that does not exist.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Which days end up together

Ignore the names and look at the groups. Eight of the fifteen readers make the same whole Monday weeks. None makes
whole Sunday weeks. `year(d), week(d)` puts 9 days into `2024-W01`: the first week of January and the last two days of
December, 366 days apart.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. The day number of a Sunday

Sunday is 0, 6 or 7 depending on the function. The same filter, "day number at least 5", keeps Friday and Saturday in
one reader, Saturday and Sunday in another and all three in a third: 35.0%, 37.8% or 53.1% of this shop's week.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. A weekly chart around New Year

The shop sells exactly the same every week. `%U` weeks restart on 1 January, so the chart shows -35% then -65%.
Whole weeks (`date_trunc`) show nothing, which is the truth.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The year with 53 weeks

2026 has 53 ISO weeks. Summed by ISO week-year, a shop with no growth grows **+1.92%** in 2026 and shrinks -1.89% in
2027. A "same week last year" join leaves 2026-W53 with no partner.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Month totals from a weekly table

A weekly table cannot give month totals: each week has to be filed under one month, so a month holds 4 or 5 whole
weeks. Against the totals by day the gap runs from **-17.65%** to **+21.19%**, and a shop that never changes appears to
move between -27.55% and +25.00% from month to month.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The totals moved overnight

Change the week start from Monday to Sunday and 16 of 48 months move, each by 20% or 25%: a whole week changes month.
Totals built from days do not use the setting and do not move.
""")

code("""print("\\n".join(section(7)))""")

md("""
## 9. Does the week start change the story?

With noise and no trend, Sunday weeks and Monday weeks disagree on the direction of the week-over-week change in
26.6% of weeks. A promotion on one Saturday and Sunday is one week of +37.8% in Monday weeks and two weeks of +19.6%
and +18.2% in Sunday weeks.
""")

code("""print("\\n".join(section(8)))""")

md("""
## 10. Joining on the week label

pandas `resample('W')` and DuckDB `date_trunc('week')` build the same 209 groups, but one names the week by its Sunday
end and the other by its Monday start. A join on the label matches 0 weeks.
""")

code("""print("\\n".join(section(9)))""")

md("""
## 11. The chart

The two-panel chart is `week_audit.png` (built by `make_chart.py`). This one shows all 48 months: the gap between a
month built from weekly totals and the same month built from days, for two week starts.
""")

code("""m = payload["months"]
truth = np.array(m["truth"])
fig, ax = plt.subplots(figsize=(9.5, 4))
for key, name, c in (("start_0", "Monday weeks", "#5b4bb7"), ("start_6", "Sunday weeks", "#d9669a")):
    ax.plot(range(len(truth)), (np.array(m[key]) / truth - 1) * 100, "o-", ms=3.5, lw=1.2, color=c, label=name)
ax.axhline(0, color="#1f2933", lw=0.8)
ax.set_xticks(range(0, len(truth), 6))
ax.set_xticklabels([m["months"][i] for i in range(0, len(truth), 6)], fontsize=8)
ax.set_ylabel("gap to the total by day, %", fontsize=9)
ax.set_title("Month totals from a weekly table, each week filed under its first day", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=9)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Name the week by a date ("week starting Monday 28 Dec 2026"), not by a number.
- If you need a number, take the year and the week from the same rule: `%G` with `%V`, never `%Y` with `%V`.
- Build month totals from days. A weekly table can only give 4-week and 5-week months.
- Write the week start next to every weekly metric, and compare a 53-week year per week, not in total.
""")

md("## 12. Try your own")

code("""# mine = date_range(dt.date(2032, 12, 20), dt.date(2033, 1, 9))
# labels = week_labels(mine)
# print({READERS[k]: v[mine.index(dt.date(2033, 1, 1))] for k, v in labels.items()})
# print(weekday_numbers(dt.date(2033, 1, 1)))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes any date:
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
