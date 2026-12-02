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
    assert B.PATH in first and "yaml-merge-key/demo" not in first


def test_code_cells_parse_and_no_modern_unions() -> None:
    for cell in B.cells:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
    assert " | None" not in B.ENGINE
    assert "__main__" not in B.EVIDENCE, "the notebook would rewrite evidence.txt"
    assert "_wz_safe_join = None" in B.ENGINE, "the optional-import try block was dropped"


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
    g = res["guards"]
    esc = {k: E.slipped(v, g["truth"]) for k, v in g["guards"].items()}
    rw = g["rewriters"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "lets 312 hostile names out": esc["startswith(base) on join"][0] == 312,
        "still lets out 124": esc["startswith(base) on normpath"][0] == 124,
        "still let all 69 symlink names out": g["truth"]["symlink"]["n"] == 69
        and esc["commonpath on normpath"][0] == 69,
        "refuses 123 legit names": esc["reject '..' and leading /"][1] == 123,
        "changes 410 or 668 legit ones": (rw["os.path.basename"]["changed"],
                                          rw["werkzeug secure_filename"]["changed"]) == (410, 668),
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
