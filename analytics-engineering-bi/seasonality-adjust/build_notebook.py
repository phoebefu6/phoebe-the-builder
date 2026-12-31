"""Generate demo.ipynb.

Plumbing copied from `metric-decomposition` (Day 245), content written fresh. The engine is EXTRACTED from explore.py
and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. All data is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/seasonality-adjust"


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
from typing import Any, Callable, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels
from statsmodels.tsa.seasonal import STL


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
# Is this growth, or is it December?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Sales jump every December. Seasonal adjustment takes the usual month pattern out so the underlying level shows. This
notebook builds fictional shops whose underlying level is known, closes 48 months one at a time, and scores what each
common adjustment said on the day. Then it measures what the adjustment itself takes away.

1. The engine
2. One December
3. Which way did the level move this month
4. The weekdays
5. The adjusted number changes after it is printed
6. How long until a turn is called
7. What the adjustment hides
8. How much of something new gets through
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study,
which takes about a minute because each month-end close is adjusted again from the start.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\nE.pd = pd\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print("\\n".join(txt.splitlines()[1:4]))""")

md("""
## 2. One December

The underlying level of this shop fell by 0.89%. Unadjusted sales rose +7.17% on November, and year on year says
+5.53%. STL says +2.25%. This is one shop, picked as the median fall; the next section scores all of them.
""")

code('print("\\n".join(section(1)))')

md("""
## 3. Which way did the level move this month

The result to keep: a reader that always says "up" is right in 61.8% of closes. Plain STL is right in 59.9%, so its
month-on-month sign is worth less than no reader at all here. Even with the true pattern known the score is 64.8%,
because one month of 1.5% noise is as large as one month of growth. Correcting for weekdays and comparing three months
with the three before reaches 70.1%.
""")

code('print("\\n".join(section(2)))')

md("""
## 4. The weekdays

A March with five Saturdays sells more than a March with four. The month pattern cannot hold that, because it differs
between years. In this shop's calendar it moves the month-on-month change by a typical 2.30 points.
""")

code('print("\\n".join(section(3)))')

md("""
## 5. The adjusted number changes after it is printed

New months change the estimated pattern, so old months are redrawn. Two years later, STL shows the opposite direction
for 28.1% of the changes it first printed. The fixed month averages flip only 6.0%: more stable, not more right.
""")

code('print("\\n".join(section(4)))')

md("""
## 6. How long until a turn is called

Year on year takes a median of 8 months to call the turn and never calls it falsely. The three-month reader takes 6
with 0.0% false calls. Robust STL treats the fall as outliers and misses it for a year in 27.0% of shops.
""")

code('print("\\n".join(section(5)))')

md("""
## 7. What the adjustment hides

Give every December from 2023 a real 20% campaign lift. At the first close STL shows 47.9% of it, a year later 6.3%:
the campaign has become "the season". The other side: one bad month, April 2024, adds a false +23.72% to April 2025
under plain STL, and -0.58% under robust STL.
""")

code('print("\\n".join(section(6)))')

md("""
## 8. How much of something new gets through

Raise only the newest month by 10%. With nine years of history STL passes 47.9% of the rise into the adjusted number
and files the rest as season; with three years, 26.4%. That is also why STL's typical miss looks small.
""")

code('print("\\n".join(section(7)))')

md("## 9. The chart")

code("""seen = payload["december_lift_seen"]
fig, ax = plt.subplots(figsize=(9, 4.8))
for m, colour in zip(seen, ("#9aa5f0", "#7cc4e8", "#5b4bb7", "#d9669a")):
    ax.plot([2023, 2024, 2025, 2026], np.array(seen[m]) * 100, color=colour, lw=2, marker="o", label=LABEL[m])
ax.axhline(0, color="#6b7684", lw=0.8)
ax.set_xticks([2023, 2024, 2025, 2026])
ax.set_ylabel("share of the real lift still visible, %")
ax.set_title("A real December campaign becomes the season", loc="left", fontsize=11)
ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.62))
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Do not read one adjusted month. Compare the last three adjusted months with the three before.
- Correct for the weekdays before adjusting.
- Keep the first print next to the redrawn one, or people will think the history was edited.
- Anything that repeats each year disappears into the season. Measure a yearly campaign outside the adjusted series.
""")

md("## 10. Try your own")

code("""# sales = np.exp(make_shops(n=1, seed=99)["log_sales"][0])   # or your own monthly totals, oldest first
# frame, says = read_series(sales, start="2017-01")
# for reader, change in says.items():
#     print(f"{reader:<14} {change:+.2%}")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes a CSV of
monthly totals: `pip install -r requirements.txt && streamlit run app.py`.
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
