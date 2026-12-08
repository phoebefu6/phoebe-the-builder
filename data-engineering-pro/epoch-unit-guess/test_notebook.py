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
    assert B.PATH in first and "date-parser-ambiguity/demo" not in first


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
    m26, m70 = r["matrix"]["2026-12-08 00:00:00"], r["matrix"]["1970-06-15 00:00:00"]
    dob, coh = "date of birth 1940-2008, stored as ms", "born 1970-1972 only, stored as ms"
    seeds = r["seeds"]
    mag = [s[dob]["magnitude"]["wrong"] for s in seeds]
    pj = [s[coh]["pandas read_json"] for s in seeds]
    wrong = lambda rule, u: [tuple(s[:2]) for s in r["sweep"][rule][u] if s[2] == "wrong"]  # noqa: E731
    claims = {
        "5 of 15 readers": len(m26) == 15 and sum(v["s"]["outcome"] == "too early" for v in m26.values()) == 5,
        "year 58904": all(m26[k]["ms"]["raw"].startswith("58904") for k in ("DuckDB to_timestamp", "PostgreSQL to_timestamp")),
        "the year 2421": m70["arrow.get"]["ms"]["raw"].startswith("2421"),
        "1966-11-01 to 1973-03-03": [wrong("magnitude", "ms")[0][0], wrong("magnitude", "ms")[-1][1]] == ["1966-11-01", "1973-03-03"],
        "1969-09-08 to": [wrong("digit count", "ms")[0][0], wrong("digit count", "ms")[-1][1]] == ["1969-09-08", "1970-04-26"],
        "No rule is wrong on a seconds column": all(not wrong(k, "s") for k in r["sweep"] if k not in ("SQLite 'auto'", "lands in 1970-2100")),
        "253 wrong dates": r["scenario"][dob]["magnitude"]["wrong"] == 253,
        "digit-count rule 28": r["scenario"][dob]["digit count"]["wrong"] == 28,
        "leaves the whole column as integers": r["scenario"][dob]["pandas read_json"]["refused"] == 3000,
        "(3,000 right)": r["scenario"][dob]["magnitude of the column median"]["right"] == 3000,
        "(2,999 wrong)": r["scenario"][coh]["magnitude of the column median"]["wrong"] == 2999,
        "246-295 of 3,000": [min(mag), max(mag)] == [246, 295],
        "29 of 30 seeds": sum(x["refused"] == 3000 for x in pj) == 29 and sum(x["right"] == 3000 for x in pj) == 1,
    }
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    if os.path.exists("README.md"):
        readme = open("README.md").read()
        for text in ("253", "246-295", "1966-11-01", "1973-03-03", "29 of 30", "58904", "2,999"):
            assert text in readme, f"{text!r} missing from the README"
    for text, ok in claims.items():
        assert text.lower() in prose.lower(), f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
