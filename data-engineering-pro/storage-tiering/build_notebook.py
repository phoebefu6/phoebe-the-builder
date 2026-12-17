"""Generate demo.ipynb.

Plumbing copied from `query-cost-guard` (Day 231), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded, so sections 1-7 reproduce evidence.txt to the character. The datasets are fictional, the rates are AWS's public list.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/storage-tiering"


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
import zlib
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
# Cold storage was not cheaper: the fees between the price list and the bill

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Six fictional datasets, six lifecycle policies, one year billed day by day at AWS's public S3 rates for US East
(N. Virginia), price list of 2026-12-14. The same reads hit every policy, so only the rule changes.

1. The engine
2. Promised against billed
3. Dataset by dataset
4. Where the money went
5. Small objects
6. Break-even lines
7. One surprise backfill
8. Year two, other seeds
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. It charges storage, padding up to the smallest billed size,
the move itself, retrieval, early deletion and the Intelligent-Tiering watching fee. This cell takes about half a minute.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. Promised against billed

`promised` is bytes times storage rate, the number on the slide. The textbook 30/90/180 rule promises **74%** off and
delivers **26%**. The cheapest class promises the most, 81%, and delivers 23%.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Dataset by dataset

No single policy wins everywhere. Choosing per dataset, and only where no read has to wait for a restore, costs
**$4,135** against $4,993 for the best single policy.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Where the money went

The training set is re-read every two weeks, so its storage falls to $383 and its reading bill becomes **$2,683**. The
snapshots live 35 days: they spend five of them in a class with a 30-day minimum and pay **$374** for days they were gone.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Small objects

Columns: S3's default today (objects under 128 KB are skipped), the filter switched off, and the same bytes packed into
128 MB objects. With the filter off, the textbook rule turns $369 into **$5,106**. Packed first, it costs $84.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Break-even lines

No simulation here, only the rates. A 20 KB object in Deep Archive repays its own move after **19.5 years**.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. One surprise backfill

Somebody re-reads the whole lake once. For Glacier IR that one day takes back **72%** of the year's saving.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. Year two, other seeds

Year one pays to move a year of old data, and more of the lake is cold later, so year two looks better: the textbook rule
reaches 49%. The snapshots stay dearer under every fixed rule, every year. All 10 seeds pick the same winners.
""")

code("""print("\\n".join(section(7)))""")

md("""
## 9. The chart

The full two-panel chart is `storage_tiering.png` (built by `make_chart.py`). This one shows the fees under the textbook rule.
""")

code("""r = payload["r"]
names = list(r)
left = np.zeros(len(names))
fig, ax = plt.subplots(figsize=(8.5, 3.8))
for fee, col in (("storage", "#5b4bb7"), ("reading", "#d9669a"), ("early delete", "#7cc4e8"), ("moving", "#9aa5f0")):
    v = np.array([r[n][TEXT]["usd"][fee] for n in names])
    ax.barh(names, v, left=left, color=col, label=fee)
    left += v
ax.scatter([r[n][BASE]["total"] for n in names], names, marker="|", s=420, color="#1f2933", label="left in Standard", zorder=3)
ax.invert_yaxis()
ax.set_xlabel("USD, first year, textbook 30/90/180 rule", fontsize=9)
ax.set_title("Two datasets end up dearer than doing nothing", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8, loc="lower right", markerscale=0.4)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Ask three things before a lifecycle rule: how big are the objects, how long do they live, how often is old data re-read.
- Never-read, large, long-lived data belongs in Deep Archive. That is where the promise is true.
- Data deleted soon after the rule fires, or re-read in full more than about once a month, is dearer in cold storage.
""")

md("## 10. Try your own")

code("""# mine = dict(gb=10.0, size=5 * MB, keep=90, part=1.0, reads=lambda age, day: np.where(age < 30, 1.0, 0.02))
# for p, v in run(datasets={"mine": mine})["mine"].items():
#     print(f"{p:26s} promised {v['sticker']:8,.0f}  billed {v['total']:8,.0f}  waited {v['waits']}")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you describe your
own dataset: `pip install -r requirements.txt && streamlit run app.py`.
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
