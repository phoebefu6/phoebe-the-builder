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
    assert B.PATH in first and "glob-semantics/demo" not in first and "scd2-builder/demo" not in first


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
    res = json.load(open("results.json"))
    v = res["study"]["variants"]
    ret, cr, rep = (v[k]["appliers"] for k in ("retry queue only", "consumer crash only", "ops replay only"))
    w = res["study"]["windows"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "(392 events)": v["retry queue only"]["kinds"]["retry"] == 392,
        "20 zombies": ret["mirror: LSN-guarded upsert"]["zombie"] == 20,
        "258 accounts wrong, 122,662 short": (ret["ledger: LSN high-water mark"]["accounts_wrong"],
                                              ret["ledger: LSN high-water mark"]["under"]
                                              - ret["ledger: LSN high-water mark"]["over"]) == (258, 122662),
        "by 992,947": cr["ledger: add every message"]["over"] - cr["ledger: add every message"]["under"] == 992947,
        "over-count by 413,635": rep["ledger: add, atomic offsets"]["over"] - rep["ledger: add, atomic offsets"]["under"]
        == 413635 == rep["ledger: dedupe ids, 1,000-msg window"]["over"]
        - rep["ledger: dedupe ids, 1,000-msg window"]["under"],
        "leaves 336 accounts wrong": all(w[k]["accounts_wrong"] == 336 for k in ("1,000", "5,000", "10,000")),
        "needs all 20,000 ids": w["keep all"]["ids_held"] == 20000 and w["keep all"]["accounts_wrong"] == 0,
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
