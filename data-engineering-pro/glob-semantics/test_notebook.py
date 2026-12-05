"""The notebook is built from the engine and reproduces evidence.txt."""

from __future__ import annotations

import ast
import json
import os

import build_notebook as B
import pytest

NB = "demo.ipynb"


def test_badges_point_at_this_build() -> None:
    first = "".join(B.cells[0]["source"])
    assert B.PATH in first and "path-joiner/demo" not in first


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
    for n in (1, 2, 3, 4):
        for line in ev.split(f"\n{n}. ")[1].split("\n\n")[0].splitlines()[1:]:
            assert line in text, f"notebook does not reproduce section {n}: {line!r}"


def test_notebook_prose_numbers_match_the_study() -> None:
    import explore as E

    res = json.load(open("results.json"))["study"]
    fx = {p: {m: (v if isinstance(v, str) else set(v)) for m, v in row.items()} for p, row in res["fixed"].items()}
    a = res["scored"]["intents"]["every CSV"]["matchers"]
    b = res["scored"]["intents"]["CSVs directly in data/"]["matchers"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "519 of 840": E.disagreements(fx) == (519, 840),
        "bash 3.2\nfinds 319": a["bash 3.2"]["matched"] == 319,
        "find 735": a["glob recursive"]["matched"] == 735 and a["zsh"]["matched"] == 735,
        "find 821": a["fnmatch"]["matched"] == 821 and a["git ls-files"]["missed_by_kind"]["top level"] == 96,
        "return 293: 215 extra": b["fnmatch"]["matched"] == 293 and b["fnmatch"]["extra"] == 215,
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
