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
    assert B.PATH in first and "fx-conversion-timing/demo" not in first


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
    for n in ("+48,114", "+1,314", "3 of 6", "56.9%", "68.8%", "6.28%", "34.5%", "4.5%", "99.5%", "9.3%", "17.1%",
              "30.4%", "9.2%", "21.0%", "0.00%", "0.081%", "0.48%", "2.4%", "12.1%", "9.4%", "72 of 300", "30.5%",
              "300 of 300", "45.5%", "288.1%", "0.000%", "0.027%"):
        assert n in prose, n
        assert n in ev, f"prose says {n} but evidence.txt does not"
