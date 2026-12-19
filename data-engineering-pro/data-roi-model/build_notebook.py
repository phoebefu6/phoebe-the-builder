"""Generate demo.ipynb.

Plumbing copied from `pipeline-cost-per-row` (Day 233), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded, so sections 1-6 reproduce evidence.txt to the character. The team and every assumption are fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/data-roi-model"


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
# Is the data team worth it? A value case a CFO can attack row by row

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A fictional data team claims value from eight initiatives. Every claimed dollar is a product of named rows in an
assumptions register, and each row carries a point value, the CFO's plausible low and high, and the evidence behind it
(measured, experiment, benchmark or opinion). The point is to let a sceptic attack the assumptions, not the total.

1. The engine
2. The claims, and the overlap cap
3. Three stances
4. Monte Carlo, two ways
5. One row at a time
6. The CFO's attack
7. Other seeds
8. The chart
9. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. An initiative's value is the product of its rows. Where
finance has measured the total gain on a line (retention), the claims on that line are scaled down so they cannot add
up to more than it.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. The claims, and the overlap cap

Three initiatives each claim a share of the same retention gain. Together they claim **144%** of what finance measured.
Capping them takes the headline from **3.02x** to **2.78x**, and **96%** of the headline rests on at least one opinion.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Three stances

Set only the opinion and benchmark rows to the CFO's low and keep everything measured: the case falls to **0.54x**.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Monte Carlo, two ways

Drawn independently, the optimistic rows cancel each other out and the case never loses money (P10 **1.65x**). But the
opinions were all written by the same team, so they are likely wrong in the same direction. Move them together and
the chance of ROI below 1 rises to **4.8%**. Neither run reaches the floor: a simulation of the team's own ranges
cannot be sceptical for the CFO.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. One row at a time

Turning hours freed into cash is the single biggest row, and it is an opinion. Most retention rows move the total by
$0 at their low, because the cap absorbs them: the argument about the dashboard's saves is not worth having.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The CFO's attack

Knock rows to their low, worst first. Four opinions are enough to take the case below 1x. Run it backwards from the
floor and one row restores break-even: whether the old process would have caught the fraud anyway. That is the thing
to measure first.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Other seeds

The two simulation answers barely move across 10 seeds.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The chart

The two-panel chart is `roi_case.png` (built by `make_chart.py`). This one shows the two simulations against the team's cost.
""")

code("""C = payload["cost"]
fig, ax = plt.subplots(figsize=(8.5, 3.6))
bins = np.linspace(0, 4, 61)
ax.hist(np.array(payload["sim"]["independent"]) / C, bins=bins, color="#9aa5f0", alpha=0.8, label="rows drawn independently")
ax.hist(np.array(payload["sim"]["together"]) / C, bins=bins, color="#d9669a", alpha=0.6, label="opinion rows move together")
ax.axvline(1, color="#1f2933", ls="--", lw=1)
ax.axvline(payload["stances"]["floor"] / C, color="#5b4bb7", lw=1.5)
ax.text(payload["stances"]["floor"] / C + 0.03, ax.get_ylim()[1] * 0.85, "evidence floor", fontsize=8, color="#5b4bb7")
ax.set_xlabel("ROI multiple", fontsize=9)
ax.set_title("Correlated opinions widen the left tail; the floor sits outside both", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Present the case as a register, not a total: each dollar traced to rows a sceptic can challenge.
- Cap claims on any line where the total gain was measured; three claimants took 144% of one.
- Report the evidence floor next to the headline. Here it is 0.54x against 2.78x.
- Measure the row that restores break-even first (here, the fraud counterfactual), not the one that is easiest to measure.
""")

md("## 9. Try your own")

code("""# reg = [dict(r) for r in REGISTER]
# for r in reg:
#     if r["key"] == "bi_cash":
#         r["point"] = 0.5   # half the freed hours become a hire not made
# print(f"point {total(stance('point', reg)) / TEAM_COST:.2f}x  floor {total(stance('floor', reg)) / TEAM_COST:.2f}x")
# print(rescue(reg))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you change the
stance and knock out an initiative's opinions: `pip install -r requirements.txt && streamlit run app.py`.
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
