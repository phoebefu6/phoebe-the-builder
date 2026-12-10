"""Generate demo.ipynb.

Plumbing copied from `hash-stability` (Day 224), content written fresh. The engine is EXTRACTED from explore.py
and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and
an import-time write would replace the executed notebook with a blank one.

Seeded (Generator(225), seeds 1-30), so the notebook reproduces evidence.txt.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/scd2-builder"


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
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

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
# History was overwritten: seven SCD2 builders against one true customer history

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A type-2 dimension keeps every past version of a customer so that "what tier was this customer on 3 March?" has an
answer. This notebook generates a true history for 2,000 fictional customers over 120 days, delivers it as nightly
snapshots and as a change-event feed, builds the dimension seven ways and scores each one against the truth.

1. The engine
2. The history that was generated
3. The clean fixture every builder passes
4. One hazard at a time
5. Every hazard at once
6. Over 30 seeds
7. The chart
8. Try your own

The two SQL builders run in a real SQLite database and the pandas builder uses real pandas comparisons.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Three builders diff nightly snapshots: the pasted SQL
load with `<>`, the same load as a pandas merge with `!=`, and a null-safe version that also closes deleted keys.
Four builders read change events: one stamps the load time, one closes the current row at the event time, one does
the same but drops any event older than the newest it has seen, and one keeps every event once and derives the
intervals from event time.

A version counts as kept when the dimension holds a row with the same customer and values whose interval overlaps
the true one. A point-in-time answer is right when exactly one row answers and its values match the truth.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = run()
out = write(r)
section = lambda n: out.split(f"\\n{n}) ")[1].split(f"\\n{n + 1}) ")[0].rstrip("\\n")
print(out.split("\\n1) ")[0].rstrip("\\n"))""")

md("""
## 2. The history that was generated

5,695 true versions. 716 of them start and end inside one day, so no nightly snapshot ever sees them. 306 events
arrive one to five days late, and 66 of those arrive after a newer event for the same customer.
""")

code("""print("1) " + section(1))""")

md("""
## 3. The clean fixture every builder passes

With no hazard switched on (one change per customer per day, no nulls, nothing late, nothing replayed, no missed
run, no deletes) all seven builders reproduce the history exactly. A test suite built on this fixture is green for
every one of them.
""")

code("""print("2) " + section(2))""")

md("""
## 4. One hazard at a time

**Nulls.** SQL `<>` returns NULL when either side is NULL, so a phone that goes from missing to a number is not a
change: 473 versions lost and 19,498 wrong answers. pandas `!=` does the opposite: a missing phone is never equal
to a missing phone, so every customer with no phone gets a new version every night: 71,162 extra rows and not one
wrong answer, which is why nobody notices until the table is 13 times too long.

**Same-day changes.** A second change on the same day costs the snapshot builders and the load-time stamp 726
versions and zero end-of-day answers. The dimension still answers "what was the tier that evening" and can no
longer answer "was this customer ever gold".

**Late events.** Stamping load time gives 842 wrong answers, closing the current row at event time 232. Dropping
late events leaves 5 wrong answers and 5 versions lost.

**Replayed batch.** No wrong answers for anyone. The two close-current builders each store 44 extra rows.

**Missed nightly run.** 91 wrong answers for all three snapshot builders: the change is stamped with the day the
job came back. **Deletes.** The two builders that never close a deleted key give 4,772 wrong answers.
""")

code("""print("3) " + section(3))""")

code("""print("4) " + section(4))""")

code("""print("5) " + section(5))""")

md("""
## 5. Every hazard at once

The hazards compound. Late events alone cost the load-time stamp 842 answers; with same-day changes and deletes in
the same feed it is 3,596, because a late event is now far more likely to land after a newer one. Closing the
current row at event time leaves 8 customers with two rows answering for the same day and 35 customers whose
current row is not their newest state. The null-safe snapshot builder is down to 92 wrong answers and still has
717 versions missing. Only the rebuild by event time matches the truth: 5,695 rows, nothing lost, nothing wrong.
""")

code("""print("6) " + section(6))""")

md("""
## 6. Over 30 seeds

The ranking does not move. The SQL `<>` builder gives 18,372-22,224 wrong answers, the null-safe snapshot builder
78-126, dropping late events 3-17, and the rebuild by event time 0 in every seed.
""")

code("""print("7) " + out.split("\\n7) ")[1].rstrip("\\n"))""")

md("""
## 7. The chart

The full figure is `scd2_builder.png` (built by `make_chart.py`). This one shows every hazard at once: wrong
point-in-time answers and versions lost, per builder.
""")

code("""m = r["main"]
names = list(m)
wrong = [m[n]["wrong as-of answers"] for n in names]
lost = [m[n]["versions lost"] for n in names]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
y = np.arange(len(names))
for ax, vals, color, title in ((axes[0], wrong, "#c0392b", "wrong point-in-time answers, of 240,000"),
                               (axes[1], lost, "#e0913c", "versions lost, of 5,695")):
    ax.barh(y, vals, height=0.6, color=color)
    for yy, v in zip(y, vals):
        ax.text(v + max(vals) * 0.015, yy, f"{v:,}", va="center", fontsize=8)
    ax.set_xlim(0, max(vals) * 1.15)
    ax.set_title(title, fontsize=9, loc="left")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
axes[0].set_yticks(y, names, fontsize=9)
axes[0].invert_yaxis()
fig.suptitle("Every hazard at once: what each SCD2 builder gets wrong", x=0.01, ha="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120, facecolor="white")
plt.show()""")

md("""
## Summary

- A clean fixture passes every builder. The differences only show when the history has nulls, same-day changes,
  late events, deletes or a missed run.
- `<>` and `!=` are not the same comparison. SQL loses the change; pandas invents one every night.
- A nightly snapshot cannot hold a version that did not survive to the end of a day, however careful the diff.
- "Close the current row" assumes events arrive in order. One late event leaves the wrong row current.
- Dropping late events keeps the table tidy and still loses the versions they carried.
- The builder that matched the truth keeps every event once, orders by event time and derives the intervals.
- Not measured: how often real feeds are late or replayed. The rates here (8% late, two replayed batches, three
  missed nights) are assumptions; the direction of each result does not depend on them, the sizes do.
""")

md("## 8. Try your own")

code("""# world = make_world(seed=7, hazards=("late events", "deletes"), n=500)
# for name in NAMES:
#     s = score(build(name, world), world)
#     print(f"{name:<38} lost {s['versions lost']:>4}  wrong {s['wrong as-of answers']:>6}")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you
switch each hazard on and off and watch the seven builders: `pip install -r requirements.txt && streamlit run app.py`.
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
