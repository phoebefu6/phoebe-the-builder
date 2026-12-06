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
    assert B.PATH in first and "sql-identifier-quoting/demo" not in first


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
    for n in (1, 2, 3, 4, 5):
        for line in ev.split(f"\n{n}. ")[1].split("\n\n")[0].splitlines()[1:]:
            assert line in text, f"notebook does not reproduce section {n}: {line!r}"


def test_notebook_prose_numbers_match_the_study() -> None:
    r = json.load(open("results.json"))
    sc, mx = r["scenario"], r["matrix"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "67 of the 300": sc["polars"]["over"] == 67,
        "median day 274": sc["polars"]["running"]["first_wrong_day"] == 274,
        "all 300 rows": sc["PostgreSQL"]["load"] == {"error (whole load)": 300},
        "18,446,744,073,709,551,615": r["extras"]["mysql_strict_cast_minus1_unsigned"] == 2**64 - 1,
        "16 tools": len(mx) == 16,
        "between 29 and 65": [min(d["over"] for d in r["seeds"]["numpy"]),
                              max(d["over"] for d in r["seeds"]["numpy"])] == [29, 65],
    }
    for text, ok in claims.items():
        assert text.lower() in prose.lower(), f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
