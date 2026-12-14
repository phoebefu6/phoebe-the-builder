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
    assert B.PATH in first and "schema-evolution-compat/demo" not in first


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
    g, t, p = res["grid"], res["tally"], {(x[0], x[1]): x for x in res["pairs"]}
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "**26.2x the bytes**": p[("timestamp filter vs the same plus dt", "duckdb")][4] == 26.2,
        "37.9x in pyarrow": p[("timestamp filter vs the same plus dt", "pyarrow")][4] == 37.9,
        "**28.4x the bytes**": p[("join on dt: typed DATE vs left as text", "duckdb")][4] == 28.4,
        "**0 rows, want 74,400**": all(g["dt >= '2026-3-1' (no zero pad)"][rd]["rows"] == 0 for rd in
                                       ("duckdb-text", "pyarrow", "pandas")) and g["dt >= '2026-3-1' (no zero pad)"]["want_rows"] == 74400,
        "pruned 14 of 17": t["duckdb"]["PRUNED"] == 14 and len(g) == 17,
        "pruned 8, refused 3": t["duckdb-text"]["PRUNED"] == 8 and t["duckdb-text"]["REFUSED"] == 3,
        "identical in all 30 seeds": res["seeds"]["distinct_grids"] == 1 and res["seeds"]["n"] == 30,
        "180 files for the same rows as 3": g["event_ts within the day (no dt)"]["duckdb"]["files"] == 180
        and g["dt = '2026-03-04'"]["duckdb"]["files"] == 3,
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
