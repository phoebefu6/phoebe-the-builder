"""Generate demo.ipynb.

Plumbing copied from `path-joiner` (Day 218), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(219) for the repo, seeds 1-30 for the range), so the notebook reproduces evidence.txt to the
character on the same machine. Every value fictional. Needs /bin/bash, zsh and git on the PATH.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/glob-semantics"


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

import fnmatch
import glob
import json
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Set, Tuple, Union

import matplotlib.pyplot as plt
import numpy as np
import pathspec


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
# The wildcard matched too much: one pattern, sixteen matchers, one real folder

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A cleanup script written in bash says `**/*.csv`. It is ported to Python, or moved into a `.gitignore`, or into a
CI `paths:` filter, and the same seven characters now mean something else. This notebook runs one pattern through
sixteen matchers on a real throwaway folder tree and counts what each returns.

1. The engine
2. Sixteen matchers, seven patterns, thirteen files
3. 'Every CSV' as `**/*.csv` in a 2,000-file repo
4. 'CSVs directly in data/' as `data/*.csv`
5. Over 30 seeds
6. The chart
7. Try your own

Needs `/bin/bash`, `zsh` and `git`. Colab and Binder run Linux, where `/bin/bash` is bash 5 (still no `globstar`
unless switched on) and the filesystem is case-sensitive, so the bash and `git ignore (fs case)` rows will differ
from the committed outputs, which were run on macOS.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Every matcher runs against real files in a temp
directory that is deleted afterwards. The shell matchers loop over the expansion and keep what `[ -f ]` accepts.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""ver = versions()
r = study()
s = seeds()
out = lines(r, s, ver)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print("\\n".join(out[:2]))""")

md("""
## 2. Sixteen matchers, seven patterns

Across seven patterns, 519 of 840 matcher-pair comparisons return different files. The ones that bite:

- macOS ships bash 3.2, which has no `globstar`: `**/*.csv` means `*/*.csv`, one folder deep, exactly like
  Python's `glob.glob` without `recursive=True`.
- `fnmatch` and plain `git ls-files` pathspecs let `*` cross `/`, so `data/*.csv` also matches
  `data/archive/2025/q4.csv`. `git ls-files ':(glob)data/*.csv'` does not.
- `glob(recursive=True)` and plain zsh skip dotfiles; `pathlib.glob` includes them.
- `pathlib.glob('data/**')` on Python 3.11 returns folders only, so a files filter gets nothing.
- An unmatched `data/[2026].csv` is passed through literally by bash, which then opens the real file whose name
  contains brackets; zsh stops with "no matches found"; Python finds nothing.
- git's ignore matching follows `core.ignorecase`, which `git init` sets from the filesystem: on this Mac `*.csv`
  in `.gitignore` also ignores `Report.CSV`, while `pathspec`, the library that claims gitignore semantics, does not.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. 'Every CSV' as `**/*.csv`

A fictional 2,000-file repo (`Generator(219)`) holds 1,021 CSVs. The intent here is "every CSV, any case,
hidden included"; that definition is a choice, so read each column as a kind of file a matcher drops. bash 3.2
finds 319. Recursive `glob` and zsh find 735 (no dotfiles). `fnmatch` and `git ls-files` find 821 because
`**/` needs at least one slash, so the 96 top-level CSVs are missed. Only git's ignore matching on a
case-insensitive filesystem finds all 1,021, which it would not on Linux.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. 'CSVs directly in data/' as `data/*.csv`

92 files wanted. `fnmatch` and plain `git ls-files` return 293: 215 extra from subfolders and hidden folders.
Every case-sensitive matcher misses the 14 `.CSV` files; `bash nocaseglob` is the only exact one.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Over 30 seeds
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The chart

The two-panel figure is `glob_semantics.png` (built by `make_chart.py`). This is the left panel alone.
""")

code("""a = r["scored"]["intents"]["every CSV"]
ms = sorted(a["matchers"], key=lambda m: a["matchers"][m]["missed"])
fig, ax = plt.subplots(figsize=(9, 5))
ax.barh(range(len(ms)), [a["matchers"][m]["matched"] for m in ms], color="#7fb38f", label="found")
ax.barh(range(len(ms)), [a["matchers"][m]["missed"] for m in ms],
        left=[a["matchers"][m]["matched"] for m in ms], color="#e8a33d", label="missed")
ax.set_yticks(range(len(ms)), ms, fontsize=9)
ax.invert_yaxis()
ax.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.08), ncol=2)
ax.set_title(f"'**/*.csv' meaning every CSV: found and missed of {a['want']:,}", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Name the matcher, not just the pattern. `**`, dotfiles, case and whether `*` crosses `/` all change by tool.
- In bash, `shopt -s globstar` needs bash 4+; macOS `/bin/bash` is 3.2 and silently treats `**` as `*`.
- In Python, `glob(recursive=True)` skips dotfiles unless `include_hidden=True` (3.11+); `pathlib.glob` keeps them.
- `fnmatch` is a string matcher, not a path matcher: `*` crosses `/`. So does a plain git pathspec; use `:(glob)`.
- Test a gitignore pattern with git itself (`git check-ignore -v`), on the OS that will run it.
""")

md("## 7. Try your own")

code("""# root = tempfile.mkdtemp()
# make_tree(root, ["a.csv", "x/.b.csv", "x/y/C.CSV"])
# for m, v in run_all(root, ["**/*.csv"])["**/*.csv"].items():
#     print(f"{m:<24}", v)
# shutil.rmtree(root)""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you edit
the tree and the pattern: `pip install -r requirements.txt && streamlit run app.py`.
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
