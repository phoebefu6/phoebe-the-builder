"""Generate demo.ipynb.

Plumbing copied from `duplicate-json-keys` (Day 215), content written fresh. The engine is EXTRACTED from explore.py
by AST at build time, so the notebook holds the library's own source text. The write lives behind __main__:
test_notebook.py imports this module, and an import-time write would replace the executed notebook with a blank one.

Everything in this build is seeded (Generator(216)), so the notebook reproduces evidence.txt to the character.
Every value is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/csv-quote-writer"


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
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.If, ast.Expr)):
            start = min([d.lineno for d in getattr(node, "decorator_list", [])] + [node.lineno]) - 1
            out.append("".join(lines[start : node.end_lineno]))
    return "\n\n".join(out).rstrip()


ENGINE = extract("explore.py")
EVIDENCE = extract("evidence.py")

EXPORTS = ["WRITERS", "READERS", "FIXTURES", "classify", "matrix", "make_feed", "feed_study", "study", "seeds",
           "score", "lines", "REAL"]

HEADER = """from __future__ import annotations

import csv
import io
import json
import os
import tempfile
import warnings
from typing import Any, Callable, Dict, List, Optional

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


# ---------------------------------------------------------------------------

md(f"""
# Our export broke their importer: one awkward value, 9 CSV writers, 6 readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

RFC 4180 says a field with a comma, a double quote or a line break goes inside double quotes, and a quote inside it
is doubled. It says nothing about backslashes, and nothing about telling an empty value from a missing one. So a
writer that looks reasonable and a reader that looks reasonable can disagree, and the disagreement shows up as
wrong notes in the importer, not as an error.

1. The engine
2. Which values survive, per writer and reader
3. What breaks, per writer
4. A 2,000-row ticket export
5. Over 30 seeds
6. The chart
7. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Seeded (`Generator(216)`), every value fictional.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = study()
s = seeds()
out = lines(r, s)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print(out[0])""")

md("""
## 2. Which values survive, per writer and reader

Each cell counts the nine awkward values (comma, quote, line break, CRLF, backslash before a quote, trailing
backslash, padding spaces, empty string, null) that come back exactly. Every RFC-style writer scores 8 of 9 in
every real reader. The one it misses is blank: a CSV cell cannot say whether it was empty or missing unless the
writer quotes the empty string and the reader honours that.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. What breaks, per writer

Backslash escaping (`doublequote=False, escapechar='\\\\'`) is what MySQL-style exports and many hand-written
exporters do. None of the five real readers understands it by default, so every quoted note and every path ending
in a backslash comes back changed. Only 3 of 54 writer-reader pairs keep empty and null apart, all into polars.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. A 2,000-row ticket export

Free-text notes with commas, quotes, line breaks and Windows paths. The backslash-escaped file reads back as 2,000
rows in every reader, no error, with 88 more notes changed than the RFC writers lose. A row-count reconciliation
passes. A naive `",".join` either refuses to load or adds rows.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Over 30 seeds
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The chart

The two-panel figure is `quoting.png` (built by `make_chart.py`). This is the left panel alone.
""")

code("""m = r["matrix"]
ws, rs = list(m), list(READERS)
grid = np.array([[score(m, w, x) for x in rs] for w in ws])
fig, ax = plt.subplots(figsize=(8, 4.6))
ax.imshow(grid, cmap="RdYlGn", vmin=0, vmax=len(FIXTURES), aspect="auto")
for i in range(len(ws)):
    for j in range(len(rs)):
        ax.text(j, i, grid[i, j], ha="center", va="center", fontsize=9)
ax.set_xticks(range(len(rs)), [x.replace(" ", "\\n") for x in rs], fontsize=8)
ax.set_yticks(range(len(ws)), ws, fontsize=8)
ax.set_title(f"Values of {len(FIXTURES)} that survive write -> read", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Any RFC 4180 writer (csv module, pandas, polars, pyarrow, duckdb) round-trips commas, quotes and line breaks
  through every real reader. Hand-rolled joins and backslash escaping do not.
- Backslash escaping is the dangerous one: the row count stays right and the notes change, no error.
- Empty and null collapse almost everywhere. If the consumer needs the difference, agree a sentinel or use Parquet.
- Test an export with the consumer's reader, not yours.
""")

md("## 7. Try your own")

code("""# my_value = 'path C:\\\\data\\\\, then "quoted"'
# rows = [["1", my_value, "Paris"], ["2", "plain", "Lyon"]]
# for w in WRITERS:
#     try:
#         print(f"{w:<19} exact in pandas: {READERS['pandas read_csv'](WRITERS[w](rows)) == rows}")
#     except Exception as e:
#         print(f"{w:<19} refused ({type(e).__name__})")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you type
a value and see every writer's bytes: `pip install -r requirements.txt && streamlit run app.py`.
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
