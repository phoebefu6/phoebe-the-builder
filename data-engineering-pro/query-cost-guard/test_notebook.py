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
    assert B.PATH in first and "small-files-problem/demo" not in first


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
    res = json.load(open("results.json"))
    q, sc, sd = res["q"], res["score"], res["seeds"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    x, s = q["one-day cross join"], q["self-join on customer"]
    peek = q["peek, LIMIT 10"]
    claims = {
        "**within a cent**": sd["max_under_usd"] < 0.01,
        "**$18.44**": f"{q['AND/OR without brackets']['usd']:.2f}" == "18.44",
        "**$144.59**": f"{res['over_usd']:.2f}" == "144.59",
        "**$109.89**": f"{sc['no SELECT *']['let_through_usd']:.2f}" == "109.89",
        "$36.16": f"{sc['must filter dt']['let_through_usd']:.2f}" == "36.16",
        "refuse 11 and 8 of the 11": [len(sc[g]["refused_ok"]) for g in ("table size", "EXPLAIN rows x width")] == [11, 8],
        "**150.6x**": f"{peek['est']['plan + footers'] / peek['usd']:.1f}" == "150.6",
        "**19,669,225 rows**": x["peak_rows"] == 19_669_225 and x["scan_rows"] == 8_870,
        "**31x under**": round(s["peak_rows"] / s["plan_peak_rows"]) == 31,
        "misses nothing at any of five budgets": len(res["sweep"]) == 5 and not any(b["missed"] for b in res["sweep"]),
        "all 10 seeds give the same": sd["distinct_grids"] == 1 and sd["n"] == 10,
    }
    flat = " ".join(prose.split())
    for text, ok in claims.items():
        assert text in flat, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
