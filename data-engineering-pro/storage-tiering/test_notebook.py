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
    assert B.PATH in first and "query-cost-guard/demo" not in first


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
    for n in (1, 2, 3, 4, 5, 6, 7):
        for line in ev.split(f"\n{n}. ")[1].split("\n\n")[0].splitlines()[1:]:
            assert line in text, f"notebook does not reproduce section {n}: {line!r}"


def test_notebook_prose_numbers_match_the_study() -> None:
    res = json.load(open("results.json"))
    r, text, base = res["r"], "textbook 30/90/180", "leave in Standard"

    def cut(p: str, key: str) -> str:
        return f"{1 - sum(d[p][key] for d in r.values()) / sum(d[base][key] for d in r.values()):.0%}"

    logs = "app logs (20 KB)"
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "promises **74%** off and delivers **26%**": (cut(text, "sticker"), cut(text, "total")) == ("74%", "26%"),
        "81%, and delivers 23%": (cut("Deep Archive at 30 days", "sticker"), cut("Deep Archive at 30 days", "total"))
        == ("81%", "23%"),
        "**$4,135**": f"{res['mix']['instant']:,.0f}" == "4,135",
        "$4,993": min(f"{sum(d[p]['total'] for d in r.values()):,.0f}" for p in res["years"]) == "4,993",
        "**$2,683**": f"{r['training set'][text]['usd']['reading']:,.0f}" == "2,683",
        "**$374**": f"{r['nightly snapshots'][text]['usd']['early delete']:,.0f}" == "374",
        "$369 into **$5,106**": f"{r[logs][base]['total']:,.0f} {res['unfiltered'][text]['total']:,.0f}" == "369 5,106",
        "it costs $84": f"{res['packed']['usd'][text]:.0f}" == "84",
        "**19.5 years**": f"{res['break_even']['Deep Archive']['months_20kb'] / 12:.1f}" == "19.5",
        "**72%**": f"{res['shock']['Glacier IR at 30 days']['extra'] / res['shock']['Glacier IR at 30 days']['saved']:.0%}"
        == "72%",
        "reaches 49%": f"{1 - res['years'][text][1] / res['years'][base][1]:.0%}" == "49%",
        "All 10 seeds pick the same winners": (res["seeds"]["n"], res["seeds"]["winners"]) == (10, 1),
        "dearer under every fixed rule": len(res["worse_year_two"]["nightly snapshots"]) == 4,
    }
    flat = " ".join(prose.split())
    for text, ok in claims.items():
        assert text in flat, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
