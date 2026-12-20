"""Generate demo.ipynb.

Plumbing copied from `data-roi-model` (Day 234), content written fresh. The engine is EXTRACTED from explore.py and
evidence.py by AST at build time. The write lives behind __main__: test_notebook.py imports this module, and an
import-time write would replace the executed notebook with a blank one.

Seeded, so sections 1-6 reproduce evidence.txt to the character. The workflow, tiers, prices and accuracies are fictional.
"""

from __future__ import annotations

import ast
import json
from typing import Any, Dict, List

REPO = "phoebefu6/phoebe-the-builder"
PATH = "data-engineering-pro/llm-unit-economics"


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
# Token cost is not the cost: price an LLM workflow per completed task

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/{REPO}/blob/main/{PATH}/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/{REPO}/main?labpath={PATH}/demo.ipynb)

A fictional support workflow (extract, summarise, resolve) runs on four fictional model tiers. Every attempt pays tokens;
a validator catches some wrong answers and flags some right ones; flagged answers are retried, then handed to a person;
wrong answers the validator misses reach the customer. A task counts once a correct answer has reached the customer.

1. The engine
2. Price per token vs cost per completed task
3. Where the money goes
4. What retries buy
5. The validator
6. The price of a wrong answer
7. Other seeds
8. The chart
9. Try your own
""")

md("""
## 1. The engine

Extracted from `explore.py` and `evidence.py` at build time. The simulation is checked against a closed form in
`test_explore.py` (no retries, all four tiers, within 4%).
""")

code(HEADER + "\n" + ENGINE + "\n\n\nE = _E()\nE.__dict__.update(globals())\n\n" + EVIDENCE)

code("""txt, payload = build()
section = lambda n: txt.split(f"\\n{n}. ")[1].split("\\n\\n")[0].splitlines()
print(txt.splitlines()[0])""")

md("""
## 2. Price per token vs cost per completed task

budget-nano is **161x** cheaper per token than premium-large and costs **5.9x** more per completed task. Tokens are
**23.1%** of the dear model's cost per task and well under 1% of the cheap ones'.
""")

code("""print("\\n".join(section(1)))""")

md("""
## 3. Where the money goes

The bill is wrong answers. budget-nano lets **19.34%** of tasks reach the customer wrong; premium-large 2.53%. The
cascade sends almost nothing to a person (0.27%) because each escalation is another chance for the validator to miss.
""")

code("""print("\\n".join(section(2)))""")

md("""
## 4. What retries buy

A retry is a second roll past a validator that misses 30% of wrong answers. On the cheap tiers that roughly doubles
the wrong answers reaching customers (budget-nano 10.13% to 19.34%) and makes the task dearer. Only the dear tiers
gain from retrying.
""")

code("""print("\\n".join(section(3)))""")

md("""
## 5. The validator

The cheap path only wins when the validator catches almost everything (99%). The validator, not the model, is what
makes a cheap model cheap.
""")

code("""print("\\n".join(section(4)))""")

md("""
## 6. The price of a wrong answer

If a wrong answer that reaches the customer costs $1 or less, the cascade wins; at $2 the mid tier; from $3 the
dear model. Put a dollar figure on an escape before comparing token prices.
""")

code("""print("\\n".join(section(5)))""")

md("""
## 7. Other seeds

The cheapest policy is the same in all 10 seeds.
""")

code("""print("\\n".join(section(6)))""")

md("""
## 8. The chart

The two-panel chart is `unit_cost.png` (built by `make_chart.py`). This one shows how each policy's cost per completed
task moves with the price of one escape.
""")

code("""sw = payload["escape_sweep"]
xs = sorted(sw)
fig, ax = plt.subplots(figsize=(8.5, 3.8))
cols = {"premium-large": "#5b4bb7", "balanced-mid": "#9aa5f0", "fast-small": "#7cc4e8", "budget-nano": "#d9669a",
        "cascade nano>mid>large": "#1f2933"}
for m, c in cols.items():
    ax.plot(xs, [sw[x][m] for x in xs], color=c, marker="o", ms=3, label=m)
ax.set_xlabel("cost of one wrong answer reaching the customer (USD)", fontsize=9)
ax.set_ylabel("USD per completed task", fontsize=9)
ax.set_title("The cheap path wins only while escapes are nearly free", loc="left", fontsize=10)
ax.legend(frameon=False, fontsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("notebook_chart.png", dpi=120)
plt.show()""")

md("""
## Summary

- Compare models by cost per completed task, not per token: here the order reverses completely.
- Price a wrong answer that reaches a customer before choosing a tier; at $1 or less the cascade wins.
- Retries on a cheap model with a leaky validator buy more escapes, not more quality.
- Measure the validator's catch rate on your own eval set; it decides more than the model's list price.
""")

md("## 9. Try your own")

code("""# a = dict(ASSUMPTIONS, detect=0.95, escape=5.0, retries=1)
# for name, chain in policies(a).items():
#     r = simulate(chain, n=10_000, a=a)
#     print(f"{name:26s} ${r['total']:.4f} per completed task, tokens {r['token_share']:.1%}")""")

md("""
---
Part of [phoebe-the-builder](https://github.com/phoebefu6/phoebe-the-builder). The Streamlit version lets you move the
validator, retries and escape cost: `pip install -r requirements.txt && streamlit run app.py`.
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
