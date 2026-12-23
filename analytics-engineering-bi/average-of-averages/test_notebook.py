"""The notebook is built from the engine and reproduces evidence.txt; prose numbers match the study."""

from __future__ import annotations

import ast
import json
import os

import build_notebook as B
import pytest

NB = "demo.ipynb"


def test_badges_point_at_this_build() -> None:
    first = "".join(B.cells[0]["source"])
    assert B.PATH in first and "top-n-with-ties/demo" not in first


def test_code_cells_parse_and_no_modern_unions() -> None:
    for cell in B.cells:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
    assert " | None" not in B.ENGINE
    assert "__main__" not in B.EVIDENCE, "the notebook would rewrite evidence.txt"


def test_executed_notebook_matches_the_evidence() -> None:
    if not os.path.exists(NB) or not os.path.exists("evidence.txt"):
        pytest.skip("notebook or evidence not built yet")
    nb = json.load(open(NB))
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert all(c.get("outputs") for c in code_cells[1:-1]), "notebook was not pre-rendered"
    outs = [o for c in code_cells for o in c["outputs"]]
    assert not any(o.get("output_type") == "error" for o in outs)
    assert any("image/png" in o.get("data", {}) for o in outs), "no chart rendered"
    text = "".join("".join(o.get("text", "")) for o in outs)
    ev = open("evidence.txt").read()
    for n in range(1, 8):
        for line in ev.split(f"\n{n}. ")[1].split("\n\n")[0].splitlines()[1:]:
            assert line in text, f"notebook does not reproduce section {n}: {line!r}"


def test_notebook_prose_numbers_are_in_the_evidence() -> None:
    ev = open("evidence.txt").read()
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    for n in ("12.34%", "17.36%", "17.43%", "15.70%", "12.35%", "24.21%", "+5.45 pp", "-5.78 pp", "+0.02 pp", "+0.78 pp",
              "15.0%", "6.0%", "0.34 pp", "-14.2 pp", "+3.6 pp", "+4.3 pp", "40,002", "324,123", "4.0%"):
        assert n in prose, n
        assert n in ev, f"prose says {n} but evidence.txt does not"
