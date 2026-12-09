"""Generate demo.ipynb.

Plumbing copied from `epoch-unit-guess` (Day 223), content written fresh. The engine is EXTRACTED from explore.py
and evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and
an import-time write would replace the executed notebook with a blank one.

Seeded (Generator(224), seeds 1-30) and every key is computed in a worker with a fixed PYTHONHASHSEED, so on the
same Python build the notebook reproduces evidence.txt. Without node the two-language section is skipped, never faked.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/hash-stability"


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

import base64
import json
import os
import pickle
import platform
import shutil
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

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
# The dedupe key changed between runs: ten row-hash recipes, one record, a new process

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A pipeline hashes each row into a dedupe key so that a row delivered twice is stored once. That only works if
the same record gets the same key tomorrow, in another process, after the source reorders its columns, and in the
service written in another language. This notebook measures which hashing recipes hold.

1. The engine
2. One record, six things that change between runs
3. Different records that get the same key
4. 1,000 orders delivered twice
5. The same with the hash seed pinned
6. Python and Node on one file
7. Over 30 seeds
8. The chart
9. Try your own

Every key is computed in a fresh Python process started with a fixed `PYTHONHASHSEED`, never in this kernel, so
the numbers do not depend on the kernel's own hash seed. Node is used when a `node` binary is present.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The ten recipes live in one source string that is
run by the worker processes. Nine are recipes people paste; the tenth, `typed canonical sha256`, is a written
byte spec: sorted field names, a type tag and length per value, NFC text, whole-number floats written as
integers, sets as their sorted members, and a refusal for any type it does not know.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = run()
out = write(r)
section = lambda n: out.split(f"\\n{n}) ")[1].split(f"\\n{n + 1}) ")[0].rstrip("\\n")
print(out.split("\\n1) ")[0].rstrip("\\n"))""")

md("""
## 2. One record, six things that change between runs

Python's built-in `hash()` is salted per process: 20 keys in 20 processes. The md5 recipes survive a new process
until the row holds a set: a set prints in hash order, so the same row gave 6 keys in 20 processes, and
`default=str` is what lets `json.dumps` print it. An equal set filled in the reverse order printed differently in
5 of 20 processes without leaving the process. `sort_keys=True` fixes column order and nothing else: `3` against
`3.0` and a decomposed accent still change the key. polars hashes a set column with the salted built-in hash.
""")

code("""print("1) " + section(1))""")

md("""
## 3. Different records that get the same key

The opposite failure: two different rows merged into one. `hash(-1)` and `hash(-2)` are both -2 in CPython, so
the built-in hash gives qty -1 and qty -2 the same key. The pipe-join gives SAME KEY to `'a|b','c'` and
`'a','b|c'`, to `None` and the text `'None'`, and to `1` and `'1'`. The JSON recipes keep all six pairs apart.
The last column is a choice, not a bug: the canonical recipe treats 1 and 1.0 as the same quantity on purpose.
""")

code("""print("2) " + section(2))""")

md("""
## 4. 1,000 orders delivered twice

3,000 fictional orders (`Generator(224)`) are keyed on day 1. On day 2 the last 1,000 arrive again in a new
process. Every re-delivered row whose key is not already stored would be inserted as a duplicate. With nothing
else changed, the built-in hash duplicates all 1,000 rows, the md5 and pandas recipes 340 (rows whose set of tags
printed in another order) and polars 605 (every row with a tag). If the columns arrive in another order, only the
`sort_keys` recipes hold at 340. If `qty` arrives as a float, every pasted recipe duplicates all 1,000 rows. The
typed canonical recipe duplicates none in every column.
""")

code("""print("3) " + section(3))""")

md("""
## 5. The same with the hash seed pinned

`PYTHONHASHSEED=0` in both processes is the usual advice. It fixes the set-order problem: the md5, pandas and
polars recipes fall to 0 when nothing else changed. It does not fix the built-in hash: 462 of 1,000 rows still
get a new key, exactly the 462 rows with a null note, because on this Python 3.11 build `hash(None)` comes from a
memory address that moves between processes. And it does nothing for column order, 3 against 3.0 or accents.
""")

code("""print("4) " + section(4))""")

md("""
## 6. Python and Node on one file

Both languages read the same JSON file and apply the same recipe. `json.dumps` and `JSON.stringify` agree on 0 of
3,000 rows by default: Python writes `", "` and `": "`, JavaScript writes no spaces, and Python escapes non-ASCII
text. With compact separators and `ensure_ascii=False` they agree on 1,575: the other 1,425 are the rows with a
whole-number amount, which Python prints as `12.0` and JavaScript as `12`. The typed canonical recipe, written
once in each language from the same byte spec, agrees on all 3,000.
""")

code("""print("5) " + section(5))""")

md("""
## 7. Over 30 seeds

With a new hash seed and nothing else changed, the md5 recipes duplicate 104-365 of 1,000 rows depending on the
pair of seeds, polars 569-642, the built-in hash all 1,000. With the seed pinned the built-in hash still
duplicates 477-529. The compact JSON recipe agrees with Node on 1,514-1,664 of 3,000 rows. The typed canonical
recipe is at 0 duplicates and 3,000 agreed in every seed.
""")

code("""print("6) " + out.split("\\n6) ")[1].rstrip("\\n"))""")

md("""
## 8. The chart

The full figure is `hash_stability.png` (built by `make_chart.py`). This one shows the first column only:
re-delivered rows that get a new key when nothing changed except the process.
""")

code("""m = r["main"]
names = list(m["redelivery"])
new = [m["redelivery"][n]["nothing else changed"] for n in names]
pin = [m["pinned"][n]["nothing else changed"] for n in names]
fig, ax = plt.subplots(figsize=(9, 4.4))
y = np.arange(len(names))
ax.barh(y - 0.2, new, height=0.38, color="#c0392b", label="new hash seed")
ax.barh(y + 0.2, pin, height=0.38, color="#f2c94c", label="PYTHONHASHSEED=0 in both")
for yy, v in list(zip(y - 0.2, new)) + list(zip(y + 0.2, pin)):
    ax.text(v + 12, yy, f"{v:,}", va="center", fontsize=8)
ax.set_yticks(y, names, fontsize=9)
ax.invert_yaxis()
ax.set_xlim(0, 1120)
ax.set_xlabel("re-delivered rows with a new key, of 1,000")
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.legend(frameon=False, fontsize=8, loc="lower right")
fig.suptitle("Same 1,000 rows, new process: duplicates inserted per recipe", x=0.01, ha="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120, facecolor="white")
plt.show()""")

md("""
## Summary

- `hash()` is for dictionaries inside one process. As a stored key it duplicates every re-delivered row, and
  pinning the seed still leaves every row with a null changed on this build.
- Hashing a printed form (`str`, a join, `json.dumps`) is stable only while the print is: column order, 3 against
  3.0, how an accent is stored and any set inside the row all change it. `default=str` hides the set problem.
- `sort_keys=True` fixes one of those four.
- The same recipe name in two languages is two recipes until the bytes are specified.
- Frame hashers (pandas, polars) depend on column order and dtype, so one null that turns an integer column into
  floats changes every key in the batch.
- A key that survives is a small written spec: sorted names, typed and length-prefixed values, one Unicode form,
  one number form, refusal of unknown types. What counts as "the same record" (is 3 the same as 3.0?) is a
  decision the spec has to state.
""")

md("## 9. Try your own")

code("""# mine = {"order_id": "A-1", "customer": "Zoë", "qty": 2, "tags": frozenset({"gift", "priority"})}
# for seed in (1, 2, 3):
#     got = worker({"mine": [mine], "moved": [reorder(mine)]}, seed)
#     for name in NAMES:
#         print(seed, name, got[name]["mine"][0][:12], got[name]["moved"][0][:12])""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you
paste any record and see which recipes keep its key: `pip install -r requirements.txt && streamlit run app.py`.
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
