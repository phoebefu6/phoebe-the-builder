"""The notebook is built from the engine and reproduces evidence.txt; prose numbers match the study."""

from __future__ import annotations

import ast
import json
import os

import build_notebook as B
import explore as E
import numpy as np
import pytest

NB = "demo.ipynb"


def test_badges_point_at_this_build() -> None:
    first = "".join(B.cells[0]["source"])
    assert B.PATH in first and "pipeline-cost-per-row/demo" not in first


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
    C = E.TEAM_COST
    raw = E.value(E.points(), cap=False)
    ret = sum(raw[n] for n, (ln, _) in E.INITIATIVES.items() if ln == "retention")
    d, e = E.simulate(), E.simulate_shared()
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "**144%**": f"{ret / 1.2e6:.0%}" == "144%",
        "**3.02x**": f"{sum(raw.values()) / C:.2f}" == "3.02",
        "**2.78x**": f"{E.total(E.points()) / C:.2f}" == "2.78",
        "**96%**": f"{E.opinion_share():.0%}" == "96%",
        "**0.54x**": f"{E.total(E.stance('floor')) / C:.2f}" == "0.54",
        "**1.65x**": f"{np.percentile(d, 10) / C:.2f}" == "1.65",
        "**4.8%**": f"{(e < C).mean():.1%}" == "4.8%",
        "Four opinions": sum(1 for s in E.attack() if s["roi"] >= 1) + 1 == 4,
    }
    for phrase, ok in claims.items():
        assert phrase in prose, phrase
        assert ok, f"prose says {phrase} but the study disagrees"
