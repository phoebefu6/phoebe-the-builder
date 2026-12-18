"""Generate demo.ipynb.

Plumbing copied from `storage-tiering` (Day 232), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded, so sections 1-6 reproduce evidence.txt to the character. The pipelines are fictional and the money is modelled.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/pipeline-cost-per-row"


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
# Which pipeline is expensive? Six unit metrics against the money a fix would save

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

Eight fictional pipelines, billed run by run for 180 days on a per-second warehouse with a 60 s minimum. Each one is
ranked by six unit-cost metrics, and each ranking is scored against the money that pipeline's fix would actually save.
The money is a model on simulated run times: every rate is in `ASSUMPTIONS`.

1. The engine
2. Eight pipelines and their fixes
3. Six metrics, scored
4. One table, two pipelines
5. The warehouse minimum
6. A full rebuild gets dearer every day
7. Other seeds
8. The chart
9. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. A run costs its work plus a 60 s idle tail, never less than
the 60 s minimum. Full rebuilds rewrite the table, incremental runs re-read three days, merges read the whole target.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. Eight pipelines and their fixes

The fix is the cheapest version the readers would accept: switch it off if nobody reads it, refresh only as often as
they need, go incremental where the data allows. **79%** of the bill is avoidable.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Six metrics, scored

Rank agreement is Spearman between a metric and the money saved. Cost per row loaded scores **0.10** and cost per
refresh **0.05**: they rank the pipelines in close to random order.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. One table, two pipelines

The same orders table, loaded two ways. Per row loaded, the incremental load looks **1,488x** dearer, because the full
rebuild loads the whole table again every hour. In money the full rebuild costs **4.8x** more.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. The warehouse minimum

The fx rates pipeline loads 300 rows a day in 288 runs. On its own warehouse, **94%** of its bill is the minimum and the
idle tail. On a warehouse that is already busy, the full rebuild becomes the biggest saving instead.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. A full rebuild gets dearer every day

The table grows, so every refresh reads and writes more for the same new rows. The incremental load stays flat.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Other seeds

The money-saved leader and the rank agreements barely move across 10 seeds: the ranking comes from the shape of the
pipelines, not the noise.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The chart

The two-panel chart is `pipeline_cost.png` (built by `make_chart.py`). This one shows the daily bill of the two orders pipelines.
""")

code("""d = payload["daily"]
fig, ax = plt.subplots(figsize=(8.5, 3.6))
for n, col in ((FULL, "#d9669a"), (INCR, "#5b4bb7"), (LEDGER, "#7cc4e8")):
    ax.plot(np.arange(1, len(d[n]) + 1), d[n], color=col, lw=1.6, label=n)
ax.set_xlabel("day", fontsize=9)
ax.set_ylabel("USD a day, modelled", fontsize=9)
ax.set_title("The full rebuild climbs with the table; the incremental load does not", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Rank pipelines by the money their fix would save, not by a unit cost.
- Cost per row loaded rewards a full rebuild for loading everything again; it ranked the second-biggest saving cheapest of eight.
- A tiny pipeline that wakes its own warehouse every five minutes can outspend one moving 6,000,000 rows a day.
""")

md("## 9. Try your own")

code("""# mine = dict(mode="full", rows0=10e6, new=50e3, runs=12, need=2, reads=5, fail=0.02, can_incr=True)
# r = study(pipelines={"mine": mine})["rows"]["mine"]
# print(f"30 days {r['m']['total cost']:,.2f}  saved {r['saved']:,.2f}  fix: {r['fix']}")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you describe your
own pipeline: `pip install -r requirements.txt && streamlit run app.py`.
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
