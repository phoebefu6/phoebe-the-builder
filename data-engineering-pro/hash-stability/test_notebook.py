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
    assert B.PATH in first and "epoch-unit-guess/demo" not in first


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
    m, seeds = r["main"], r["seeds"]
    red, pin, lang, shape = m["redelivery"], m["pinned"], m["languages"], m["shape"]
    md5s = [n for n in red if n.startswith("md5")] + ["pandas hash_pandas_object"]
    nothing = "nothing else changed"
    span = lambda key, name, col: [f(s[key][name][col] for s in seeds) for f in (min, max)]  # noqa: E731
    agree = [s["languages"]["agree"]["md5(json sorted compact utf8)"] for s in seeds]
    canon = "typed canonical sha256"
    claims = {
        "20 keys in 20 processes": r["probe"]["hash(tuple(values))"]["new process"] == "20 keys in 20 processes",
        "6 keys in 20 processes": r["probe"]["md5(json sort_keys)"]["new process, row holds a set"] == "6 keys in 20 processes",
        "5 of 20 processes": r["probe"]["md5(str(row))"]["same process, the set was filled in reverse"] == "changed in 5 of 20 processes",
        "qty -1 and qty -2 the same key": r["collisions"]["hash(tuple(values))"]["qty -1 vs qty -2"] == "SAME KEY",
        "keep all six pairs apart": all(v == "different" for v in r["collisions"]["md5(json sort_keys)"].values()),
        "recipes 340": all(red[n][nothing] == 340 for n in md5s) and shape["2+ tags"] >= 340,
        "polars 605": red["polars hash_rows"][nothing] == 605 == shape["1+ tags"],
        "hold at 340": [n for n in red if red[n]["columns arrive in another order"] == 340] == ["md5(json sort_keys)", "md5(json sorted compact utf8)"],
        "every pasted recipe duplicates all 1,000": all(red[n]["qty arrives as 3.0, not 3"] == 1000 for n in red if n != canon),
        "duplicates none in every column": all(red[canon][c] == 0 and pin[canon][c] == 0 for c in red[canon] if c != "distinct keys on day 1"),
        "462 of 1,000": pin["hash(tuple(values))"][nothing] == 462 == shape["a null note"],
        "fall to 0": all(pin[n][nothing] == 0 for n in md5s + ["polars hash_rows"]),
        "0 of\n3,000 rows by default": lang["agree"]["md5(json sort_keys)"] == 0 and lang["agree"]["md5(json.dumps)"] == 0,
        "agree on 1,575": lang["agree"]["md5(json sorted compact utf8)"] == 1575 == 3000 - lang["rows with a whole-number amount"],
        "the other 1,425": lang["rows with a whole-number amount"] == 1425,
        "agrees on all 3,000": lang["agree"][canon] == 3000 and all(s["languages"]["agree"][canon] == 3000 for s in seeds),
        "104-365": span("redelivery", "md5(str(row))", nothing) == [104, 365],
        "569-642": span("redelivery", "polars hash_rows", nothing) == [569, 642],
        "477-529": span("pinned", "hash(tuple(values))", nothing) == [477, 529]
        and all(s["pinned"]["hash(tuple(values))"][nothing] == s["shape"]["a null note"] for s in seeds),
        "1,514-1,664": [min(agree), max(agree)] == [1514, 1664],
    }
    prose = "".join("".join(c["source"]) for c in B.cells if c["cell_type"] == "markdown")
    if os.path.exists("README.md"):
        readme = open("README.md").read()
        for text in ("340", "605", "462", "1,575", "1,425", "104-365", "477-529", "1,514-1,664", "6 keys in 20"):
            assert text in readme, f"{text!r} missing from the README"
    for text, ok in claims.items():
        assert text.lower() in prose.lower(), f"{text!r} missing from the notebook prose"
        assert ok, f"{text!r} no longer matches the study"
