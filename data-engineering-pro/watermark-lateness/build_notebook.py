"""Generate demo.ipynb.

Plumbing copied from `cdc-replay` (Day 226), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(227), seeds 1-30), so the notebook reproduces evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/watermark-lateness"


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
# The late events never landed: one day of courier events through eight watermark strategies

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A streaming job publishes revenue per 5-minute window. It has to decide when a window is finished, and it decides
with a watermark: "nothing older than this is still coming". Events that arrive after their window closed are
dropped, with no error. This notebook sends one fictional day of courier events (a food-delivery app, four regions
= four input partitions) through eight strategies and scores each against the truth. Three ordinary hazards:
couriers working underground whose app queues events until it reconnects, a producer in one region that stalls for
25 minutes at the dinner peak, and a region that closes overnight so its partition goes quiet.

1. The engine
2. Each hazard alone
3. All three together
4. Who loses
5. The delay you pick
6. Over 30 seeds
7. The chart
8. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Every watermark is a cumulative maximum over the
arrival-ordered log: global (max event time minus a delay, as Spark's `withWatermark`) or the minimum over input
partitions with an optional idleness timeout (as Flink and Beam). The semantics are simulated from the engines'
documented behaviour, not run on the engines.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = study()
s = seeds()
out = lines(r, s)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print(out[0])""")

md("""
## 2. Each hazard alone

Each cell is events dropped / windows whose first published revenue is wrong / p99 wait after a window ends.

- **Producer stall.** A global watermark keeps moving on the other three regions, so when region 1 flushes its 25
  buffered minutes every one of them is behind the watermark: 705 events dropped, the same with a 10 s or a 2 min
  delay. A per-partition minimum waits for the stalled region and drops nothing, at a cost of up to 25 minutes.
- **Idle partition.** That same minimum waits for the closed region too: night windows are held for hours (p99
  4h46m). The standard fix, an idleness timeout, removes the wait and **brings back exactly the 705 dropped events
  of the stall**: a partition with no traffic looks the same as a partition whose producer is stuck.
- **Offline couriers.** Out of order inside a partition, so no partitioning trick helps; only the delay does.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. All three together

Processing-time windows drop nothing and get 286 of 288 windows wrong. The 2-hour update strategy ends exact but
its first published answer is wrong in 245 windows and it sends 1,814 corrections downstream. The nightly batch is
exact and 13 hours late at the median.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Who loses

Dropped revenue is not a random sample. Underground couriers are 5% of events and lose 39.1% of their revenue under a
2-minute global watermark while everyone else loses 1.25% (the stalled region). A completeness metric of 96.8% hides a
group that is short by more than a third.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. The delay you pick

Waiting buys completeness, and the curve is not smooth: every minute of delay up to 10 minutes recovers little, then
30 minutes recovers almost everything (0.12% lost), and exact needs 2 hours.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Over 30 seeds
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. The chart

The three-panel figure is `watermark_lateness.png` (built by `make_chart.py`). This is the dinner peak alone.
""")

code("""names = ("global watermark, 2 min", "per-partition min, 2 min", "per-partition min, 2 min, idle 1 min")
ser = series(227, names)
hrs = [17 + i / 12 for i in range(len(ser["truth"]))]
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.axvspan(18, 18 + 25 / 60, color="#fdecc8")
ax.plot(hrs, [v / 100 for v in ser["truth"]], color="#1f2933", lw=2.2, label="truth")
for nm, ls, c in zip(names, ("-", "--", ":"), ("#c0392b", "#2b6cb0", "#e8a33d")):
    ax.plot(hrs, [v / 100 for v in ser[nm]], color=c, ls=ls, lw=1.4, label=nm)
ax.set_xlabel("event time, hour of day", fontsize=9)
ax.set_ylabel("revenue per window", fontsize=9)
ax.legend(fontsize=8, frameon=False, loc="upper left")
ax.set_title("Dinner peak, first published revenue against the truth", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- A global watermark drops a stalled partition's backlog whole; a per-partition minimum saves it and then waits
  hours on an idle partition; an idleness timeout cannot tell idle from stalled and drops the backlog again.
- Late data is concentrated in whoever is offline, so a dropped percentage overall understates the damage to them.
- Exact live numbers need allowed lateness with corrections, which means the first answer is often wrong and every
  consumer has to accept updates.
""")

md("## 8. Try your own")

code("""# for hz in [("offline couriers",), ("producer stall",), ("idle partition",)]:
#     x = E.run(7, hz)
#     print(hz, {k: v["dropped"] for k, v in x["strategies"].items()})""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version switches the
hazards on and off: `pip install -r requirements.txt && streamlit run app.py`.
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
