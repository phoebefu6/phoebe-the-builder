"""Generate demo.ipynb.

Plumbing copied from `csv-quote-writer` (Day 216), content written fresh. The engine is EXTRACTED from explore.py
by AST at build time, so the notebook holds the library's own source text. The write lives behind __main__:
test_notebook.py imports this module, and an import-time write would replace the executed notebook with a blank one.

Everything in this build is seeded (Generator(217)), so the notebook reproduces evidence.txt to the character.
Every value is fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/yaml-merge-key"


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

EXPORTS = ["PY_READERS", "READERS", "FIXTURES", "verdict", "matrix", "make_fleet", "fleet_study", "study",
           "seeds", "lines", "deep_merge", "nested_anchor_fix", "alias_cap"]

HEADER = """from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import warnings
from typing import Any, Callable, Dict, List, Optional

import matplotlib.pyplot as plt
import numpy as np
import yaml

__file__ = os.path.abspath("explore.py")  # explore's HERE: node_readers.js sits next to the notebook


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
# The override did not apply: `<<: *defaults` through 13 YAML readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

The merge key `<<` lets a YAML config inherit a block of defaults. It is a YAML 1.1 type. YAML 1.2 dropped it from
the core schema, so a reader that follows 1.2 keeps `<<` as an ordinary key and inherits nothing. Readers that do
merge agree it is shallow: override one nested key and the whole nested block is replaced. Neither raises.

1. The engine
2. Nine fixtures through every reader
3. Three camps
4. A 300-service config fleet
5. Over 30 seeds
6. The chart
7. Try your own

The JavaScript readers (js-yaml, yaml) run through Node if `npm ci` has been run here; otherwise only the eight
Python readers appear.
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. Seeded (`Generator(217)`), every value fictional.
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""r = study()
s = seeds()
out = lines(r, s)
section = lambda n: [l for l in "\\n".join(out).split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()]
print(out[0])""")

md("""
## 2. Nine fixtures through every reader

S means the reader returned what the YAML 1.1 merge spec says. Only ruamel.yaml scores 9 of 9. PyYAML's safe
loader takes the LAST of two `<<` keys where the spec says a duplicate key is an error, and it refuses an anchor
name used twice, which YAML allows.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Three camps

The same `<<: *defaults` is merged by 8 readers, kept as a plain key by 4 and refused by 1. js-yaml 5 and the
`yaml` package's default parse are in the literal camp: the service gets a key called `<<` and none of the defaults,
with no warning. Every merging reader drops `port` when a service overrides only `db.host`.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. A 300-service config fleet

Each service merges one `defaults` anchor; 108 override a single key inside `db` or `cache`. The merging readers
get 192 services exactly right and every one of the 108 nested overrides wrong. The `yaml` package refuses the
whole file once one anchor is aliased 100 times. Anchoring the nested blocks and merging them at that level too
fixes every merging reader.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Over 30 seeds
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The chart

The two-panel figure is `merge_key.png` (built by `make_chart.py`). This is the left panel alone.
""")

code("""m = r["matrix"]
fx, rd = list(m), list(next(iter(m.values())))
code_of = {"spec": 0, "other": 1, "refuse": 2, "literal": 3}
grid = np.array([[code_of[m[f][x]["verdict"]] for f in fx] for x in rd])
fig, ax = plt.subplots(figsize=(9, 5))
ax.imshow(grid, cmap="RdYlGn_r", vmin=0, vmax=3, aspect="auto")
for i in range(len(rd)):
    for j in range(len(fx)):
        ax.text(j, i, m[fx[j]][rd[i]]["verdict"][0].upper(), ha="center", va="center", fontsize=8)
ax.set_xticks(range(len(fx)), [f.replace(" ", "\\n", 1) for f in fx], fontsize=7)
ax.set_yticks(range(len(rd)), rd, fontsize=8)
ax.set_title("S spec, O other, R refused, L kept << as a key", loc="left", fontsize=10)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- `<<` is not portable. PyYAML, ruamel and OmegaConf merge it; js-yaml 5, the `yaml` package's default and a
  strict YAML 1.2 loader keep it as a key and inherit nothing, silently.
- Every merging reader is shallow. Overriding one nested key drops its siblings.
- The `yaml` package refuses a file that uses one anchor 100 times or more, unless `maxAliasCount: -1`.
- Fix inside YAML: anchor each nested block and merge it where you override it. Or deep-merge in code and skip `<<`.
""")

md("## 7. Try your own")

code("""# my_doc = "base: &base {retries: 3, db: &db {host: a, port: 1}}\\nsvc:\\n  <<: *base\\n  db: {<<: *db, host: b}\\n"
# for name, fn in PY_READERS.items():
#     try:
#         print(f"{name:<22} {fn(my_doc)}")
#     except Exception as e:
#         print(f"{name:<22} refused ({type(e).__name__})")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you paste
a config and see every reader's result: `pip install -r requirements.txt && npm ci && streamlit run app.py`.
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
