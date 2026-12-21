"""Generate demo.ipynb.

Plumbing copied from `llm-unit-economics` (Day 235), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded, so sections 1-7 reproduce evidence.txt to the character. The shop and its traffic are fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/segment-mover"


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

import itertools

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm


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
# Which segment moved the metric? Five automated segment scans against a planted answer

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A fictional shop: 6 countries x 3 devices x 5 channels x 2 visitor types, 300,000 visits a week. Two weeks are
simulated in three worlds where we know the answer: one segment broke (Android users in Germany convert 30% worse),
only the traffic mix changed (paid social goes from 18% to 30% of visits), or nothing changed. Five segment scans
look at all 107 slices of depth 1 and 2 and name a culprit; a sixth answers the mix question first.

1. The engine
2. One fortnight in each world
3. Right answer, 300 fortnights per world
4. Flags raised
5. Small slices and the real cause
6. Where the top slice lands
7. Size of the break
8. Other seeds
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. `test_explore.py` checks that the shift-share split
(rate effect + mix effect) reconciles to the total change exactly, and that BH matches a hand-worked example.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. One fortnight in each world

When the segment broke, the headline moved **-0.006 pp**: nobody would open an investigation. When only the mix changed,
the headline fell **-0.227 pp**, every scan named a segment (four of five named `country=US`), and the shift-share
split says the rate effect was positive.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Right answer, 300 fortnights per world

`raw_z` finds the broken segment most often (**88.7%**) and is right **2.0%** of the time when nothing changed. Every
scan is right **0.0%** of the time in the mix world, because a mix shift moves real slice rates. Answering the mix
question first (`mix_first`) is right **99.7%** there and costs 4.7 points of power when a segment broke (66.3% vs 71.0%).
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Flags raised

With nothing changed, `pct_change` flags **15.80** slices a week and `raw_z` flags at least one in **98.0%** of weeks.
BH keeps that to 4.3%. In the mix world BH still flags **14.04** slices: the correction controls noise, not confounding.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Small slices and the real cause

Ranking by percentage change picks a slice with a median **1.4%** of traffic when nothing changed. In the mix world
`channel=paid_social`, the only thing that changed, is flagged in **1.7%** of fortnights: its own rate never moved.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Where the top slice lands

Ranking flagged slices by their contribution to the total sends **11.0%** of answers to a parent (`country=DE` or
`device=android`): a parent carries the same lost conversions as the broken child, plus noise.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Size of the break

Contribution ranking is the only method that gets worse as the break grows: **48.5%** at a 50% drop, because the
parents' contribution grows exactly as fast as the child's.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. Other seeds

`mix_first` is right in the mix world in 98-100% of fortnights on every seed; BH alone is right 0%.
""")

code("""print("\\n".join(section(7)))""")

md("""
## 9. The chart

The two-panel chart is `scan_audit.png` (built by `make_chart.py`). This one shows the shift-share split per world.
""")

code("""d = payload["decomp"]
fig, ax = plt.subplots(figsize=(8.5, 3.6))
worlds = ["planted", "mix", "null"]
ax.bar([i - 0.2 for i in range(3)], [d[w]["rate"] * 100 for w in worlds], 0.4, color="#5b4bb7", label="rate effect")
ax.bar([i + 0.2 for i in range(3)], [d[w]["mix"] * 100 for w in worlds], 0.4, color="#d9669a", label="mix effect")
ax.axhline(0, color="#1f2933", lw=0.8)
ax.set_xticks(range(3))
ax.set_xticklabels(["one segment broke", "only the mix changed", "nothing changed"], fontsize=9)
ax.set_ylabel("percentage points", fontsize=9)
ax.set_title("Split the change before you scan for a segment", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Split the change into rate and mix before scanning; a mix shift makes every slice scan blame a segment.
- Correct for the 107 slices you looked at (BH): uncorrected z flags something in 98.0% of quiet weeks.
- Rank flagged slices by |z|, not by percentage change (picks small slices) or contribution (picks parents).
- A 30% break in a 4.2% slice moved the headline -0.006 pp: scan every week, not only when the headline moves.
""")

md("## 10. Try your own")

code("""# v0, c0, v1, c1 = draw("planted", np.random.default_rng(7))   # or your own visits/conversions per cell
# r = culprit(v0, c0, v1, c1)
# print(r["decomp"], r.get("slice", r["verdict"]))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you plant a
break and a mix shift: `pip install -r requirements.txt && streamlit run app.py`.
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
