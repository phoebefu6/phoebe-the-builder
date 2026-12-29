"""Generate demo.ipynb.

Plumbing copied from `late-arriving-facts` (Day 243), content written fresh. The engine is EXTRACTED from explore.py
and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. The ledger is fictional and the rates are simulated.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/fx-conversion-timing"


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
# Revenue moved after the close: which exchange rate converts the ledger

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

One fictional ledger in four currencies is converted to USD by every common rate convention: the rate on the invoice
date, the monthly average, the month-end rate, the prior month-end rate, the rate on the payment date, and today's
rate applied to all history. The ledger is exactly flat in local currency, so every movement in USD comes from the
rate. The rates are simulated, not market data.

1. The engine
2. The same ledger under five conventions
3. Growth of a flat business
4. A dashboard that converts history at today's rate
5. When in the month the invoices are raised
6. Which monthly average?
7. Booked on the invoice date, paid later
8. Calmer and wilder currencies
9. How the rate is stored
10. The chart
11. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study
in a few seconds. On Colab, first run `!pip install duckdb` if it is missing.

The rates are a seeded random walk with no drift and an assumed yearly volatility of 7% to 10%. The currency codes
are labels for "a quote near 1" and "a quote near 0.007". There is no single true USD figure, so every gap is
measured against the rate on the invoice date.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print("\\n".join(txt.splitlines()[1:5]))""")

md("""
## 2. The same ledger under five conventions

The monthly average rate stays within 0.04% of invoice-date conversion on average. The month-end rate is 0.63% away
in a typical month and 1.71% in the widest. In December 2025 the five conventions spread 3.33% apart on one month of
revenue. Over 24 months the totals almost agree (-0.01% for the month-end rate): the gap is in which month gets the
revenue, not in how much there is.
""")

code('print("\\n".join(section(1)))')

md("""
## 3. Growth of a flat business

Every month repeats the same invoices, so growth at fixed rates is 0.00%. Converted at the invoice-date rate the
business shows moves from -2.25% to +1.48% a month. The four booking conventions do not all agree on whether a month
was up or down in 15 of 23 months.
""")

code('print("\\n".join(section(2)))')

md("""
## 4. A dashboard that converts history at today's rate

Many dashboards keep local amounts and multiply by the latest rate. A closed month read again 30 days later has
moved 0.93% on average and by 1% or more in 10 of 24 months. After 90 days the mean move is 1.74% and the largest
5.67%. Full-year 2025 read on each day of 2026 ranges over 4.45% and changes on 261 of 365 days.
""")

code('print("\\n".join(section(3)))')

md("""
## 5. When in the month the invoices are raised

The monthly average is close only because invoices are spread over the month. With 90% of invoices raised in the
last three days its gap grows from 0.04% to 0.52%, and the month-end rate becomes the closer one at 0.14%.
""")

code('print("\\n".join(section(4)))')

md("""
## 6. Which monthly average?

A negative result. Averaging business days only, or averaging the inverse quote and flipping it back, moves a month
by 0.0253% and 0.0092% on average. The definition of the average matters far less than the choice of convention.
""")

code('print("\\n".join(section(5)))')

md("""
## 7. Booked on the invoice date, paid later

Invoices are paid 30 to 60 days later at a different rate. 71.5% of invoices settle more than 1% away from the
booked value and 28.1% more than 3% away. With no drift in the rates the total nets to -0.14%, but single months run
from -3.11% to +1.43%.
""")

code('print("\\n".join(section(6)))')

md("""
## 8. Calmer and wilder currencies

Every gap scales in line with volatility. Doubling it takes the month-end gap from 0.63% to 1.28% and the 90-day
restatement from 1.74% to 3.51%.
""")

code('print("\\n".join(section(7)))')

md("""
## 9. How the rate is stored

DuckDB casts the rate into a DECIMAL column. With two decimals a quote near 0.0067 is stored as 0.01 and that
currency's revenue is overstated by +61.969%. Four decimals look safe on the total (+0.044%) but a single invoice is
off by up to 0.868%. Storing the quote the other way round, units per USD, is accurate at two decimals.
""")

code('print("\\n".join(section(8)))')

md("## 10. The chart")

code("""months = pd.to_datetime(payload["months"])
spot = np.array(payload["table"]["spot"])
fig, ax = plt.subplots(figsize=(9, 4.8))
for key, label, colour in (("avg", "monthly average rate", "#9aa5f0"), ("month_end", "month-end rate", "#5b4bb7"),
                           ("prior_month_end", "prior month-end rate", "#7cc4e8"),
                           ("payment", "rate on the payment date", "#d9669a")):
    ax.plot(months, (np.array(payload["table"][key]) / spot - 1) * 100, color=colour, lw=2, marker="o", ms=3, label=label)
ax.axhline(0, color="#6b7684", lw=0.8)
ax.set_ylim(-5.2, 1.9)
ax.set_ylabel("gap to the invoice-date rate, % of the month's revenue")
ax.set_title("One ledger, five revenue figures every month", loc="left", fontsize=11)
ax.legend(frameon=False, loc="lower left")
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Pick one convention, write it into the metric definition, and store the USD value at booking. The conventions
  agree on the two-year total and disagree on the month.
- Never convert closed history at today's rate unless the report is labelled as constant-currency.
- The monthly average is a fair stand-in for invoice-date rates only when billing is spread over the month.
- Store rates with at least six decimals, or quote small currencies as units per USD.
""")

md("## 11. Try your own")

code("""# my_rates = make_rates(seed=21, vol_scale=1.5)
# my_ledger = make_ledger(per_month=200, end_loaded=0.5)
# print(gap_table(monthly(my_ledger, my_rates)))
# r = restatement(my_ledger, my_rates, [30, 90])
# print(r.move.abs().groupby(r.k).agg(["mean", "max"]))
# print(stored_rate_error(my_ledger, my_rates, places=3))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes any
volatility, any share of month-end billing and any re-read delay: `pip install -r requirements.txt && streamlit run app.py`.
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
