"""The notebook is built from the engine and reproduces evidence.txt; the prose numbers match results.json."""

from __future__ import annotations

import ast
import json
import os

import build_notebook as B
import pytest

NB = "demo.ipynb"


def test_badges_point_at_this_build() -> None:
    first = "".join(B.cells[0]["source"])
    assert B.PATH in first and "hash-stability/demo" not in first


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
    for line in open("evidence.txt").read().splitlines():
        if line.strip():
            assert line in text, f"notebook does not reproduce: {line!r}"


def test_prose_numbers_match_the_study() -> None:
    r = json.load(open("results.json"))
    sh, single, m, seeds = r["shape"], r["single"], r["main"], r["seeds"]
    sql, pdn, safe, load, close, drop, rebuild = list(m)
    W, L, X = "wrong as-of answers", "versions lost", "rows minus true versions"
    span = lambda name, key: [f(s[name][key] for s in seeds) for f in (min, max)]  # noqa: E731
    claims = {
        "5,695 true versions": sh["true versions"] == 5695 == m[rebuild]["rows"],
        "716 of them": sh["versions that never reach an end of day"] == 716,
        "306 events": sh["events that arrive late"] == 306,
        "66 of those": sh["late events overtaken by a newer one"] == 66,
        "all seven builders reproduce": all(s[L] == 0 and s[W] == 0 and s[X] == 0 for s in r["clean"].values()),
        "473 versions lost and 19,498 wrong answers": single["nulls"][sql][L] == 473 and single["nulls"][sql][W] == 19498,
        "71,162 extra rows and not one": single["nulls"][pdn][X] == 71162 and single["nulls"][pdn][W] == 0,
        "13 times too long": round(m[pdn]["rows"] / sh["true versions"]) == 13,
        "726": all(single["same-day changes"][n][L] == 726 and single["same-day changes"][n][W] == 0 for n in (sql, pdn, safe, load)),
        "842 wrong answers, closing the current row at event time 232": single["late events"][load][W] == 842
        and single["late events"][close][W] == 232,
        "5 wrong answers and 5 versions lost": single["late events"][drop][W] == 5 == single["late events"][drop][L],
        "No wrong answers for anyone": all(s[W] == 0 for s in single["replayed batch"].values()),
        "44 extra rows": single["replayed batch"][load][X] == 44 == single["replayed batch"][close][X],
        "91 wrong answers": all(single["missed nightly run"][n][W] == 91 for n in (sql, pdn, safe)),
        "4,772 wrong answers": single["deletes"][sql][W] == 4772 == single["deletes"][pdn][W] and single["deletes"][safe][W] == 0,
        "it is 3,596": m[load][W] == 3596,
        "8 customers": m[close]["customers with overlapping rows"] == 8,
        "35 customers": m[close]["customers with a wrong current row"] == 35,
        "92 wrong answers": m[safe][W] == 92,
        "717 versions missing": m[safe][L] == 717,
        "nothing lost, nothing wrong": m[rebuild][L] == 0 and m[rebuild][W] == 0,
        "18,372-22,224": span(sql, W) == [18372, 22224],
        "78-126": span(safe, W) == [78, 126],
        "3-17": span(drop, W) == [3, 17],
        "0 in every seed": span(rebuild, W) == [0, 0] and span(rebuild, L) == [0, 0],
    }
    prose = " ".join("".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown").split())
    if os.path.exists("README.md"):
        readme = open("README.md").read()
        for text in ("5,695", "716", "19,498", "71,162", "726", "842", "3,596", "4,772", "717", "18,372-22,224"):
            assert text in readme, f"{text!r} missing from the README"
    for text, ok in claims.items():
        assert text.lower() in prose.lower(), f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
