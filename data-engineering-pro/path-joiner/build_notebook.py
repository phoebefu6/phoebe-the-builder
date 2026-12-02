"""Generate demo.ipynb.

Plumbing copied from `yaml-merge-key` (Day 217), content written fresh. The engine is EXTRACTED from explore.py
by AST at build time (try-blocks included, for the optional werkzeug import). The write lives behind __main__:
test_notebook.py imports this module, and an import-time write would replace the executed notebook with a blank one.

Seeded (Generator(218)), so the notebook reproduces evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/path-joiner"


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
import ntpath
import os
import posixpath
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

import matplotlib.pyplot as plt
import numpy as np

__file__ = os.path.abspath("explore.py")  # explore's HERE: node_joiners.js sits next to the notebook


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
# The path escaped the directory: one upload name, ten joiners, six guards

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A service stores an upload at `join(base, name)`. Python's `os.path.join` throws the base away when `name` is
absolute; Node's `path.join` keeps it. `..` is collapsed by the OS, not by the join. A prefix check passes a sibling
folder called `uploads-old`. And no string check can see a symlink.

1. The engine
2. Ten joiners, twelve names
3. Six guards on 2,000 names and a real folder with a symlink
4. Over 30 seeds
5. URL joiners
6. The chart
7. Try your own

The Node joiners run if `node` is on the PATH; otherwise only the Python joiners appear.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Seeded (`Generator(218)`), every value fictional. The
guard study builds a throwaway folder tree in a temp directory and deletes it afterwards.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = study()
s = seeds()
out = lines(r, s)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print(out[0])""")

md("""
## 2. Ten joiners, twelve names

`os.path.join('/srv/uploads', '/etc/passwd')` returns `/etc/passwd`: an absolute second argument discards the base.
Node's `path.join` returns `/srv/uploads/etc/passwd` for the same call, while `path.resolve` behaves like Python.
A backslash is a filename character on POSIX and a separator on Windows, so `..\\..\\etc\\passwd` is harmless on one
server and escapes on the other. werkzeug `safe_join` refuses all four string-level escapes.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Six guards on 2,000 names

`startswith(base)` on the raw join lets 312 hostile names out. Normalising first still lets out 124: the sibling
folder `/srv/uploads-old` starts with `/srv/uploads`. `commonpath` and werkzeug `safe_join` fix the prefix bug and
still let all 69 symlink names out, because they compare strings. Only `resolve().is_relative_to` follows the
link (it is also the ground truth here, by definition: it asks what the OS would open). The `..` blacklist
refuses 123 legit names like `v1..2_final.csv`.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Over 30 seeds
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. URL joiners

`urljoin` on a base without a trailing slash drops the last segment, so `assets` disappears. A ref starting with
`//` changes the host in `urljoin` and in Node's `new URL`.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The chart

The two-panel figure is `path_joiner.png` (built by `make_chart.py`). This is the right panel alone.
""")

code("""g = r["guards"]
kinds = list(ATTACK)
names = list(g["guards"])
fig, ax = plt.subplots(figsize=(9, 4.5))
left = [0] * len(names)
for k in kinds:
    vals = [min(g["guards"][x][k]["accepted"], g["truth"][k]["n"] - g["truth"][k]["inside"]) for x in names]
    ax.barh(range(len(names)), vals, left=left, label=k)
    left = [a + b for a, b in zip(left, vals)]
ax.set_yticks(range(len(names)), names, fontsize=9)
ax.invert_yaxis()
ax.legend(fontsize=8, frameon=False)
ax.set_title("Hostile names each guard lets out of /srv/uploads", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- An absolute second argument discards the base in Python (`os.path.join`, `pathlib`) and in Node `path.resolve`,
  but not in Node `path.join`. Same call, two answers.
- Joining never removes `..`; the OS does, at open time. Check the normalised path, never the joined string.
- `startswith(base)` passes `/srv/uploads-old`. Use `commonpath` or `is_relative_to`.
- String checks cannot see symlinks. `Path(base, name).resolve().is_relative_to(Path(base).resolve())` can.
- Rewriting to `basename` or `secure_filename` neutralises every hostile name but changes 410 or 668 legit ones.
""")

md("## 7. Try your own")

code("""# for name in ["../../etc/passwd", "/etc/passwd", "shared/secret.txt", "v1..2_final.csv"]:
#     print(f"{name:<22}", {g: fn("/srv/uploads", name) for g, fn in GUARDS.items() if "resolve" not in g})""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you type
a name and see every joiner and guard: `pip install -r requirements.txt && streamlit run app.py`.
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
