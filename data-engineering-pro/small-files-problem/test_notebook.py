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
    assert B.PATH in first and "partition-pruning/demo" not in first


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
    lay, be, two = res["layouts"], res["break_even"], res["two_million"]
    full = "SUM(amount) (one column)"
    hour = "one hour by event_ts"
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    disk = lay["4,096 files"]["bytes_on_disk"] / lay["8 files"]["bytes_on_disk"]
    yearly = lay["4,096 files"]["q"][full]["duckdb"]["remote"]["usd"] * 2000 * 365
    rg = lay["1 file, 1 row group"]["q"][hour]["duckdb"]["bytes"] / lay["1 file, 8 row groups"]["q"][hour]["duckdb"]["bytes"]
    claims = {
        "**2 read calls per file**": res["per_file_calls"] == 2.0,
        "**1.59x the bytes on disk**": f"{disk:.2f}" == "1.59",
        "**$2,410.31 a year**": f"{yearly:,.2f}" == "2,410.31",
        "**$1.61 and 2.1 h per full query**": f"{two['usd']:.2f}" == "1.61" and f"{two['secs'] / 3600:.1f}" == "2.1",
        "**exactly the 8,192 calls of one full query**": lay["4,096 files"]["q"][full]["duckdb"]["calls"] == 8192,
        "**pays back after 2 queries**": be["queries"] == 2,
        "**5.7x the bytes**": f"{rg:.1f}" == "5.7",
        "6.4-12.5x": res["seeds"]["hour_ratio_min"] == 6.4 and res["seeds"]["hour_ratio_max"] == 12.5,
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
