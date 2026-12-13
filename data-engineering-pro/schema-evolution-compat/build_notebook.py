"""Generate demo.ipynb.

Plumbing copied from `watermark-lateness` (Day 227), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded (Generator(228), seeds 1-30), so the notebook reproduces evidence.txt to the character. Every value fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/schema-evolution-compat"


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

import io
import json
import os
import platform
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")  # dynamic messages need the pure backend
try:
    import fastavro
except ImportError:  # Colab / Binder
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "fastavro"], check=True)
    import fastavro
import matplotlib.pyplot as plt
import numpy as np
import pyarrow as pa
import pyarrow.dataset as pds
import pyarrow.parquet as pq
import pydantic
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory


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
# The consumer broke: one schema change through four real readers

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A producer changes the order schema. A registry (the portfolio's own Day 98 `schema-registry`) says the change is
safe, or breaking, from rules. This notebook applies twelve ordinary changes to 1,000 fictional orders and reads them
with four real readers - Avro (fastavro schema resolution), Parquet (pyarrow, read with the consumer's schema), JSON
(a pydantic v2 consumer model) and Protobuf (proto3 wire format) - in both directions:

- **backward**: a consumer already on the new schema reads data written with the old one;
- **forward**: a consumer still on the old schema reads data written with the new one.

Every row has an intended value: the writer's value in the reader's declared type, the reader's default when the
writer never had the field, or a refusal when the reader's contract cannot hold it. Each read is then **exact**,
**refused** (correctly), **needless** (refused rows it could have read) or **silent** (no error, rows wrong).

1. The engine
2. Twelve changes, both directions
3. The registry against the readers
4. Which verdicts were wrong
5. Per format
6. Over 30 seeds
7. The chart
8. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The readers are the real libraries; nothing about their
behaviour is simulated. The registry verdicts are what Day 98's `registry.py` returns for each change (a test re-runs
it).
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. Twelve changes, both directions

Read across a row: the same change is exact in one format and silently wrong in another. A rename is free in
Protobuf (the field number carries the meaning) and turns the column into 1,000 nulls in Parquet. An int-to-string
change is exact in Parquet (it casts) and reads as empty strings in Protobuf (the wire type no longer matches, so the
field is skipped as unknown).
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. The registry against the readers

Over 96 reads the registry agrees with the reader 51 times. It said **safe** 12 times where the reader returned wrong
rows with no error, and **break** 25 times where the reader was exact.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. Which verdicts were wrong

The registry said safe for 12 (change, direction) reads; **7 of them went wrong in at least one format**. Two of those
are a direction swap: it marks *add a required field* as forward-breaking and *remove a field* as backward-breaking,
and every reader shows the opposite - adding a required field breaks the new consumer reading old data, removing one
breaks the old consumer reading new data. Two are the "safe" widenings: float to double changes the Protobuf wire
type (1,000 prices read as 0.0), and an old float consumer rounds 969 of 1,000 new double prices in Parquet. Making a
field nullable is safe for the new consumer and silently hands the old one 222 nulls (Parquet) or empty strings
(Protobuf).
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. Per format

Avro is never silent: it either resolves the change exactly or refuses, and 6 of its refusals were rows it could have
read (no reader-side alias, or long to int with values that all fit). Parquet and Protobuf are silent 10 times each,
because a missing column becomes null and a missing proto3 field becomes its zero value - neither can say "I do not
have this". So "is this change compatible?" has no answer without naming the reader.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. Over 30 seeds

The outcome grid is identical in all 30 seeds: which reader is exact, refuses or is silent depends on the change,
not on the data. Only the number of wrong rows moves, with the share of values that hit the edge case (ids above
2^31, null coupons, prices that are not exact in 32 bits).
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. The chart

The full grid is `schema_evolution_compat.png` (built by `make_chart.py`). This one counts outcomes per reader.
""")

code("""fmt = payload["per_format"]
cols = {"EXACT": "#9fd3b1", "REFUSED": "#f4c77d", "NEEDLESS": "#b9aee0", "SILENT": "#e0786c"}
fig, ax = plt.subplots(figsize=(8, 3.4))
left = np.zeros(len(fmt))
for k, c in cols.items():
    vals = np.array([fmt[f][k] for f in fmt])
    ax.barh(list(fmt), vals, left=left, color=c, label=k.lower())
    for i, v in enumerate(vals):
        if v:
            ax.text(left[i] + v / 2, i, str(v), ha="center", va="center", fontsize=9)
    left += vals
ax.invert_yaxis()
ax.set_xlabel("of 24 reads (12 changes x 2 directions)", fontsize=9)
ax.legend(fontsize=8, frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- A compatibility verdict from rules, without naming the reader, was wrong for 7 of the 12 reads it called safe.
- Avro refuses instead of guessing; Parquet and Protobuf fill what they do not have with nulls and zeros, so their
  breaks are silent.
- Test a schema change by reading old data with the new consumer and new data with the old consumer, in the formats
  you actually ship, and compare rows, not exit codes.
""")

md("## 8. Try your own")

code("""# E.CHANGES["drop default"] = (lambda s: [dict(f, default=E.NODEF) if f["name"] == "coupon" else f for f in s], (True, True))
# x = E.run(7, 1000, ["drop default"])
# for d in ("backward", "forward"):
#     print(d, {f: x["drop default"][d][f]["outcome"] for f in E.FORMATS})""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you pick
the changes: `pip install -r requirements.txt && streamlit run app.py`.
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
