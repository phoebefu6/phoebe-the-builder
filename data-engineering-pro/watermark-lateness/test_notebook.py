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
    assert B.PATH in first and "cdc-replay/demo" not in first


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
    v = res["study"]["variants"]
    st, idl, a = (v[k]["strategies"] for k in ("producer stall", "idle partition", "all three"))
    sw = res["study"]["sweep"]
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    claims = {
        "705 events dropped": st["global watermark, 2 min"]["dropped"] == 705
        == st["per-partition min, 2 min, idle 1 min"]["dropped"],
        "4h46m": idl["per-partition min, 2 min"]["lat_p99"] // 60 == 4 * 60 + 46,
        "286 of 288": a["processing-time windows"]["final_wrong"] == 286,
        "in 245 windows": a["per-partition min + idle + 2 h updates"]["first_wrong"] == 245,
        "1,814 corrections": a["per-partition min + idle + 2 h updates"]["updates"] == 1814,
        "lose 39.1%": a["global watermark, 2 min"]["under_dropped_pct"] == 39.1,
        "loses 1.25%": a["global watermark, 2 min"]["rest_dropped_pct"] == 1.25,
        "96.8%": round(100 - a["global watermark, 2 min"]["dropped_pct"], 1) == 96.8,
        "(0.12% lost)": sw["1800"]["dropped_pct"] == 0.12,
        "13 hours late": round(a["nightly batch at 01:00"]["lat_p50"] / 3600) == 13,
    }
    for text, ok in claims.items():
        assert text in prose, f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
