"""Generate demo.ipynb.

Plumbing copied from `growth-from-zero` (Day 241), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Everything is seeded and reproduces evidence.txt to the character. All ids are fictional random numbers.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "analytics-engineering-bi/distinct-count-approx"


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
from typing import Any, Dict, List, Tuple

import duckdb
import matplotlib.pyplot as plt
import numpy as np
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
# Close enough to be wrong: approximate distinct counts in practice

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

An approximate distinct count is sold as "about 2% off". Two real readers (DuckDB `approx_count_distinct`, polars
`approx_n_unique`) and a hand-written HyperLogLog count the same fictional ids, and the exact count of the same rows
is the truth. Then the decisions a dashboard makes with those counts are replayed.

1. The engine
2. How far off is one answer?
3. Small counts
4. The same customers, stored differently
5. Did unique visitors grow this week?
6. Which campaign reached the most people?
7. A publishing rule at 1,000 members
8. Conversion rate from two approximate counts
9. The chart
10. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The next cell defines it; the one after runs every study,
in a few seconds. On Colab, first run `!pip install duckdb polars` if they are missing; other versions may give
different answers, which is the point of the study.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[1])""")

md("""
## 2. How far off is one answer?

100 tables at each of four sizes. The textbook standard error of HyperLogLog is 1.04 / sqrt(registers): 13.00% with 64
registers and 0.81% with 16,384. DuckDB's answers spread like the 64-register sketch (mean sd 12.49%) and polars'
like the 16,384-register one (0.58%). The hand-written sketch lands on the textbook figure at all three sizes.
""")

code('print("\\n".join(section(1)))')

md("""
## 3. Small counts

Below a few hundred, polars is usually exactly right. DuckDB is exactly right for 39.0% of tables with 10 distinct
ids and 2.5% of tables with 100.
""")

code('print("\\n".join(section(2)))')

md("""
## 4. The same customers, stored differently

The same 100,000 customer ids. Row order, duplicates and thread count change nothing: the answer is repeatable. The
column type changes it, because the hash sees different bytes: DuckDB says 96,025 for BIGINT and 106,510 for text.
""")

code('print("\\n".join(section(3)))')

md("""
## 5. Did unique visitors grow this week?

Every fictional site truly grew. When visitors rose 1%, DuckDB's count shows a fall at 45.7% of sites and polars' at
10.7%. Returning visitors hash the same both weeks, so part of the error cancels, yet at 80% returning DuckDB still
shows a fall at 7.0% of sites that grew 20%.
""")

code('print("\\n".join(section(4)))')

md("""
## 6. Which campaign reached the most people?

Twenty campaigns, each 5% larger than the one before. DuckDB names the true top campaign in 43.0% of months.
""")

code('print("\\n".join(section(5)))')

md("""
## 7. A publishing rule at 1,000 members

A segment is published only when it has at least 1,000 members. With DuckDB's count 24.1% of the calls are wrong and
a segment of 800 gets published. With polars' count 1.1% are wrong.
""")

code('print("\\n".join(section(6)))')

md("""
## 8. Conversion rate from two approximate counts

Every store truly converts 5.00%. Dividing one approximate count by another prints 2.78% to 7.88% with DuckDB and
4.88% to 5.09% with polars.
""")

code('print("\\n".join(section(7)))')

md("## 9. The chart")

code("""names = list(payload["errors"])
fig, ax = plt.subplots(figsize=(8.5, 4.6))
jit = np.random.default_rng(0)
for i, (name, colour) in enumerate(zip(names, ["#d9669a", "#5b4bb7", "#7cc4e8", "#7cc4e8", "#7cc4e8"])):
    e = np.array(payload["errors"][name]) * 100
    ax.scatter(e, len(names) - 1 - i + jit.uniform(-0.2, 0.2, len(e)), s=14, color=colour, alpha=0.7)
ax.axvline(0, color="#6b7684", lw=0.8)
ax.set_yticks(range(len(names)))
ax.set_yticklabels(names[::-1], fontsize=9)
ax.set_xlabel("error of one answer, % of the exact count")
ax.set_title("100 tables of 100,000 distinct ids", loc="left", fontsize=11)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Measure the error of your own engine and version before trusting "about 2%". Here it is 12.49% in one tool and
  0.58% in the other.
- A change is readable only when it is several times the error of the count behind it.
- Use the exact count for rankings, thresholds, ratios and anything under a few thousand rows.
- The approximate count is repeatable, so a wrong answer stays wrong on every refresh. Repeatable is not accurate.
""")

md("## 10. Try your own")

code("""# mine = fresh_ids(np.random.default_rng(11), 25_000)
# print(count_one(mine))
# print({2 ** p: round(hll(mine, p)) for p in HAND_P})
# weeks = two_weeks(np.random.default_rng(12), 5_000, 0.03, 0.8)
# print(count_groups(table(weeks)))""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version takes any count
and any weekly change: `pip install -r requirements.txt && streamlit run app.py`.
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
