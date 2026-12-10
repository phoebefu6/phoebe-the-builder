"""Generate demo.ipynb.

Plumbing copied from `glob-semantics` (Day 219), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(226), seeds 1-30), so the notebook reproduces evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/cdc-replay"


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
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np

Event = Dict[str, Any]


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
# The replay double-counted: one CDC log, two sinks, nine appliers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A change-data-capture feed is delivered at least once. Three ordinary things make "at least" bite: an event that
fails goes to a retry queue and comes back after newer events for the same account; ops re-sends an archived hour
after fixing something downstream; and the consumer crashes and restarts from its last committed offset. This
notebook sends one fictional log through two sinks - a MIRROR of current balances and a LEDGER that sums the
amounts - with nine appliers, all SQL in SQLite.

1. The engine
2. Each hazard alone
3. All three together
4. What exactly-once costs
5. Over 30 seeds
6. The chart
7. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Truth is the log applied once, in LSN order. The atomic
consumer writes the sink and its offset in one transaction and really ROLLBACKs on a crash.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = study()
s = seeds()
out = lines(r, s)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print(out[0])""")

md("""
## 2. Each hazard alone

Each hazard breaks something different, so no single fix covers all three:

- **Late retries** (392 events) make a blind upsert write old balances over new ones. An LSN guard stops that, but
  a delete removes the row and the guard with it, so a late update re-creates a closed account: 20 zombies. Only
  a tombstone that keeps the LSN is exact.
- The same guard reused on the ledger (skip anything at or below the account's highest LSN) **throws away the
  late money**: 258 accounts wrong, 122,662 short. A sum needs every event once, not the newest.
- **Consumer crashes** re-apply up to 500 messages each. Harmless to the mirror (an in-order replay ends where it
  started), it double-counts the ledger by 992,947. Atomic offsets fix it.
- **The ops replay** is a second delivery that offsets know nothing about: atomic offsets and a 1,000-message
  dedupe window both still over-count by 413,635.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. All three together
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. What exactly-once costs

A dedupe table of applied event ids makes the ledger exact, but only if it remembers back as far as the oldest
re-send. A window of 500 messages (the commit interval) absorbs the crashes; the ops replay re-sends events from
thousands of messages earlier, so every window up to 10,000 leaves 336 accounts wrong. Exact needs all 20,000 ids,
and that table grows with every event for as long as a replay of that history is possible.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Over 30 seeds
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The chart

The three-panel figure is `cdc_replay.png` (built by `make_chart.py`). This is the ledger panel alone.
""")

code("""a = r["variants"]["all three"]["appliers"]
led = [k for k in a if k.startswith("ledger")]
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.barh(range(len(led)), [a[k]["over"] / 1000 for k in led], color="#c0392b", label="over-counted")
ax.barh(range(len(led)), [-a[k]["under"] / 1000 for k in led], color="#2b6cb0", label="under-counted")
ax.axvline(0, color="#1f2933", lw=0.8)
ax.set_yticks(range(len(led)), [k.replace("ledger: ", "") for k in led], fontsize=9)
ax.invert_yaxis()
ax.set_xlabel("money, thousands", fontsize=9)
ax.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.2), ncol=2)
ax.set_title("Ledger, all three hazards: money over- and under-counted", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- A mirror and a ledger need different fixes. The mirror needs "newest wins" (LSN guard) plus tombstones; the
  ledger needs "each event once" (an idempotency key), and the mirror's guard silently loses late money there.
- Atomic offset commits fix crash redelivery only. A retry queue and a manual replay are separate deliveries.
- Exactly-once is a memory bill: the dedupe state must span the oldest replay anyone might run.
""")

md("## 7. Try your own")

code("""# for hz in [("retry queue",), ("ops replay",), ("consumer crash",)]:
#     x = E.run(7, hz)
#     print(hz, {k: v for k, v in x["appliers"]["ledger: add every message"].items() if k in ("over", "under")})""")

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
