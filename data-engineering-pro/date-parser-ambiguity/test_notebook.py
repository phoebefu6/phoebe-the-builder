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
    assert B.PATH in first and "int-overflow-cast/demo" not in first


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
    for line in open("evidence.txt").read().splitlines()[1:]:
        if line.strip():
            assert line in text, f"notebook does not reproduce: {line!r}"


def test_notebook_prose_numbers_match_the_study() -> None:
    r = json.load(open("results.json"))
    uk, iso = r["scenario"]["UK dd/mm/yyyy"], r["scenario"]["ISO yyyy-mm-dd"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    pandas_ref = [x["refused"] for x in r["seeds"]["UK dd/mm/yyyy"]["pandas"]]
    claims = {
        "723 orders": uk["dateutil"]["wrong"] == 723,
        "35.4% of revenue": round(uk["dateutil"]["wrong_month_share"], 3) == 0.354,
        "1,209 empty": uk["Node new Date (Singapore)"]["empty"] == 1209,
        "16 of 30 seeds": r["seed_first_row_ambiguous"] == 16 and sum(pandas_ref) == 16,
        "665-761 rows": [min(x["wrong"] for x in r["seeds"]["UK dd/mm/yyyy"]["dateutil"]),
                         max(x["wrong"] for x in r["seeds"]["UK dd/mm/yyyy"]["dateutil"])] == [665, 761],
        "17 readers": len(r["matrix"]) == 17,
        "every date one day early": iso["Node new Date (New York)"]["wrong"] == 2000,
        "5 month-first, 5 day-first": [sum(v["03/04/2026"]["outcome"] == k for v in r["matrix"].values())
                                       for k in ("MDY", "DMY")] == [5, 5],
    }
    for text, ok in claims.items():
        assert text.lower() in prose.lower(), f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
