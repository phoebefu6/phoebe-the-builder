"""Generate demo.ipynb.

Plumbing copied from `fx-conversion-timing` (Day 244), content written fresh. The engine is EXTRACTED from explore.py
and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. All data is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/metric-decomposition"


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
from itertools import permutations
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
# Which driver moved it: one change, every bridge

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Revenue is visits x conversion x order value. When all three move at once, the change has to be split between them
for the bridge slide. This notebook runs every common way of doing that split on the same fictional changes and
measures where they part: the one-at-a-time bridge, the waterfall in each bar order, the average of all orders
(Shapley) and the log-mean method (LMDI). A joint change has no true split, so the bridges are compared with each
other, not with a right answer.

1. The engine
2. One change, every bridge
3. The one-at-a-time bridge does not add up
4. The waterfall depends on the order of the bars
5. Two bridges that add up without an order
6. The yearly bridge is not the sum of the monthly bridges
7. New lines and negative margins
8. Splitting one driver into two
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study
in a few seconds. It needs only NumPy and matplotlib.

Each study draws 5,000 fictional before/after pairs. Every driver changes independently by a log-normal factor; the
"typical change per driver" is the spread of that factor.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print("\\n".join(txt.splitlines()[1:4]))""")

md("""
## 2. One change, every bridge

Visits +15.0%, conversion -5.0%, order value +16.0%. Revenue moves by +48,114. The one-at-a-time bridge leaves
+1,314 unassigned. The waterfall adds up, but visits is the largest bar in 3 of 6 orders and order value in the
other 3 of 6. Order value's bar runs from 56.9% to 68.8% of the change depending on where it sits on the slide.
""")

code('print("\\n".join(section(1)))')

md("""
## 3. The one-at-a-time bridge does not add up

"Change one driver, hold the others" leaves a piece of the change with no owner. When drivers move about 10% each,
the median left over is 6.28% of the change, and in 34.5% of pairs it is a tenth of the change or more. In 4.5% of
pairs the left over is larger than the change itself: the drivers pulled in opposite directions and the total barely
moved. Holding the others at the after value leaves the opposite sign in 99.5% of pairs.
""")

code('print("\\n".join(section(2)))')

md("""
## 4. The waterfall depends on the order of the bars

A waterfall adds up exactly, in every order, and each order gives different bars. At 10% per driver the six orders
name different largest bars in 9.3% of pairs; at 20% in 17.1% and at 40% in 30.4%. The widest bar swings by a median
of 9.2% of the change at 10% per driver, and by 25% or more in 21.0% of pairs. One thing does not happen: with
positive drivers a bar never changes sign with the order (0.0% at every size).
""")

code('print("\\n".join(section(3)))')

md("""
## 5. Two bridges that add up without an order

A negative result. The average of all orders (Shapley) and the log-mean method (LMDI) are built differently and
nearly agree: at 10% per driver they never name different largest bars (0.00%) and their median gap is 0.081% of the
change. Even at 40% they part on the largest bar in only 0.48% of pairs. Stretching the one-at-a-time bars pro rata
is not a third member of this group: at 10% it puts the opposite sign on a bar in 2.4% of pairs.
""")

code('print("\\n".join(section(4)))')

md("""
## 6. The yearly bridge is not the sum of the monthly bridges

Twelve monthly bridges added up, and one bridge from January to December, explain the same yearly change with
different bars. The median gap on the widest bar is 12.1% of the change for a fixed-order waterfall, 9.4% for
Shapley and 9.2% for LMDI. No method here removes it: the split depends on the path, and the two versions answer
different questions.
""")

code('print("\\n".join(section(5)))')

md("""
## 7. New lines and negative margins

Profit = units x price x margin rate over 300 fictional product lines. LMDI takes logs, so it has no answer when a
driver is zero or negative: 72 of 300 lines, holding 30.5% of the absolute profit change. Shapley answers on
300 of 300. On the 19 new lines, a waterfall with units as the last bar gives units everything; with units first, units
gets anywhere from 45.5% to 288.1% of the change.
""")

code('print("\\n".join(section(6)))')

md("""
## 8. Splitting one driver into two

A second negative result. Reporting conversion as add-to-basket rate x checkout rate does not change LMDI's bar for
visits at all (0.000%) and moves Shapley's by a median of 0.027% of the change at 10% per driver. The level of
detail in the driver tree is not what moves the answer; the choice of bridge is.
""")

code('print("\\n".join(section(7)))')

md("## 9. The chart")

code("""x = np.arange(len(payload["sizes"]))
fig, ax = plt.subplots(figsize=(9, 4.8))
ax.plot(x, np.array(payload["order_split"]) * 100, color="#5b4bb7", lw=2, marker="o",
        label="waterfall orders name different largest bars, % of pairs")
ax.plot(x, np.array(payload["residual_median"]) * 100, color="#d9669a", lw=2, marker="D",
        label="one-at-a-time bridge: median left over, % of the change")
ax.set_xticks(x)
ax.set_xticklabels([f"{s:.0%}" for s in payload["sizes"]])
ax.set_xlabel("typical change per driver")
ax.set_title("The larger the change, the more the bridges part", loc="left", fontsize=11)
ax.legend(frameon=False, loc="upper left")
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Do not use the one-at-a-time bridge on a slide: it leaves part of the change with no owner.
- A waterfall is fine if the order is stated and kept the same every period. If nobody can defend the order, use the
  average of all orders (Shapley).
- Shapley and LMDI agree closely on positive drivers. Use Shapley when a driver can be zero or negative.
- Do not add monthly bridges to get the yearly one. Say which of the two the slide shows.
""")

md("## 10. Try your own")

code("""# t = bridge_table(before=(80_000, 0.025, 45.0), after=(90_000, 0.022, 52.0))
# for name, bars in t["rows"].items():
#     print(f"{name:<16}", np.round(bars), "adds to", round(float(bars.sum())))
# print("largest bar across waterfall orders:", [t["names"][i] for i in t["waterfall_tops"]])
# b, a = make_pairs(n=2000, sd=0.15, seed=5)
# print("orders disagree on the largest bar:", order_report(b, a)["split_top"].mean())""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes any
before and after values for the three drivers: `pip install -r requirements.txt && streamlit run app.py`.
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
