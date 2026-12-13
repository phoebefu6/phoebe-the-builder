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
    assert B.PATH in first and "watermark-lateness/demo" not in first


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
    res = json.load(open("results.json"))
    t, f, g = res["tally"], res["per_format"], res["grid"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    safe_wrong = res["by_direction"]["safe, a reader went wrong"]
    claims = {
        "agrees with the reader 51 times": t["agree"] == 51,
        "12 times where the reader returned wrong": t["safe_but_silent"] == 12,
        "**break** 25 times": t["break_but_exact"] == 25,
        "7 of them went wrong": len(safe_wrong) == 7 and len(safe_wrong) + len(res["by_direction"]["safe, all four exact"]) == 12,
        "1,000 prices read as 0.0": g["widen float -> double"]["backward"]["protobuf"]["wrong"] == 1000,
        "rounds 969 of 1,000": g["widen float -> double"]["forward"]["parquet"]["wrong"] == 969,
        "222 nulls": g["required -> nullable"]["forward"]["parquet"]["wrong"] == 222,
        "6 of its refusals": f["avro"]["NEEDLESS"] == 6 and f["avro"]["SILENT"] == 0,
        "silent 10 times each": f["parquet"]["SILENT"] == 10 == f["protobuf"]["SILENT"],
        "identical in all 30 seeds": res["seeds"]["distinct_outcome_grids"] == 1,
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
