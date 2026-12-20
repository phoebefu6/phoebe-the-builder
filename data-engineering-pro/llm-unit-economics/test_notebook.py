"""The notebook is built from the engine and reproduces evidence.txt; prose numbers match the study."""

from __future__ import annotations

import ast
import json
import os

import build_notebook as B
import explore as E
import pytest

NB = "demo.ipynb"


def test_badges_point_at_this_build() -> None:
    first = "".join(B.cells[0]["source"])
    assert B.PATH in first and "data-roi-model/demo" not in first


def test_code_cells_parse_and_no_modern_unions() -> None:
    for cell in B.cells:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
    assert " | None" not in B.ENGINE
    assert "__main__" not in B.EVIDENCE, "the notebook would rewrite evidence.txt"


def test_executed_notebook_matches_the_evidence_file() -> None:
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
    for n in (1, 2, 3, 4, 5, 6):
        for line in ev.split(f"\n{n}. ")[1].split("\n\n")[0].splitlines()[1:]:
            assert line in text, f"notebook does not reproduce section {n}: {line!r}"


def test_notebook_prose_numbers_match_the_study() -> None:
    t = E.table()
    lp = E.list_price
    nano = E.simulate(["budget-nano"], a=dict(E.ASSUMPTIONS, retries=0))
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "**161x**": f"{lp('premium-large') / lp('budget-nano'):.0f}" == "161",
        "**5.9x**": f"{t['budget-nano']['total'] / t['premium-large']['total']:.1f}" == "5.9",
        "**23.1%**": f"{t['premium-large']['token_share']:.1%}" == "23.1%",
        "**19.34%**": f"{t['budget-nano']['escaped']:.2%}" == "19.34%",
        "10.13% to 19.34%": f"{nano['escaped']:.2%}" == "10.13%",
        "(0.27%)": f"{t['cascade nano>mid>large']['to_human']:.2%}" == "0.27%",
    }
    for phrase, ok in claims.items():
        assert phrase in prose, phrase
        assert ok, f"prose says {phrase} but the study disagrees"
