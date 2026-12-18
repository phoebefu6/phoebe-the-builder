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
    assert B.PATH in first and "storage-tiering/demo" not in first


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
    rows, sh = res["rows"], res["shared"]
    tot = sum(r["m"]["total cost"] for r in rows.values())
    full, incr = rows["orders (full rebuild)"]["m"], rows["orders (incremental)"]["m"]
    fx_own, fx_sh = rows["fx rates"]["m"]["total cost"], sh["fx rates"]["m"]["total cost"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "**79%** of the bill is avoidable": f"{sum(r['saved'] for r in rows.values()) / tot:.0%}" == "79%",
        "scores **0.10**": f"{res['score']['cost per row loaded']['rho']:.2f}" == "0.10",
        "refresh **0.05**": f"{res['score']['cost per refresh']['rho']:.2f}" == "0.05",
        "**1,488x** dearer": f"{incr['cost per row loaded'] / full['cost per row loaded']:,.0f}" == "1,488",
        "costs **4.8x** more": f"{full['total cost'] / incr['total cost']:.1f}" == "4.8",
        "**94%** of its bill": f"{1 - fx_sh / fx_own:.0%}" == "94%",
        "the full rebuild becomes the biggest saving": res["shared_top"] == "orders (full rebuild)",
        "across 10 seeds": res["seeds"]["n"] == 10 and res["seeds"]["tops"] == ["fx rates"],
    }
    flat = " ".join(prose.split())
    for text, ok in claims.items():
        assert text in flat, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
