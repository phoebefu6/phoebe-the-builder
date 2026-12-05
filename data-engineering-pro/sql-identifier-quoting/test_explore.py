"""The findings the README states, asserted against real engines (servers skipped when unavailable)."""

from __future__ import annotations

import json
import os

import explore as E
import numpy as np
import pytest


def test_sqlite_and_duckdb_match_quoted_names_case_insensitively() -> None:
    for eng in (E.SQLite(), E.DuckDB()):
        p = E.fixed_probe(eng)
        d = p["decls"]['quoted "Orders"("OrderID")']
        assert d["stored"] == "OrderID"
        assert all(v == "ok" for v in d["column_refs"].values()), eng.name
        assert p["ddl"]['twin columns "id" and "ID"'] != "ok", eng.name


def test_reserved_words_differ_by_engine() -> None:
    s, d = E.fixed_probe(E.SQLite()), E.fixed_probe(E.DuckDB())
    assert s["ddl"]["reserved word window"] == "ok"
    assert d["ddl"]["reserved word window"] != "ok"


@pytest.fixture(scope="module")
def pg() -> E.Engine:
    pytest.importorskip("pgserver")
    pytest.importorskip("psycopg")
    try:
        eng = E.Postgres()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"embedded PostgreSQL would not start: {e}")
    yield eng
    eng.close()


def test_postgres_folds_unquoted_and_matches_quoted_exactly(pg: E.Engine) -> None:
    p = E.fixed_probe(pg)
    u = p["decls"]["unquoted Orders(OrderID)"]
    assert u["stored"] == "orderid" and u["column_refs"]['"OrderID"'] == "error"
    q = p["decls"]['quoted "Orders"("OrderID")']
    assert q["stored"] == "OrderID" and q["column_refs"]["OrderID"] == "error"


def test_postgres_silent_wrong_column(pg: E.Engine) -> None:
    p = E.fixed_probe(pg)
    assert p["twin_unquoted_ID"] == 1, "unquoted ID should resolve to the lower-case twin"
    assert p["select_user_unquoted"].startswith("not the column")


def test_warehouse_generator_is_seeded() -> None:
    a = E.make_warehouse(np.random.default_rng(220))
    b = E.make_warehouse(np.random.default_rng(220))
    assert a == b and len(a) == 300


def test_committed_evidence_numbers() -> None:
    if not os.path.exists("results.json"):
        pytest.skip("evidence not built yet")
    r = json.load(open("results.json"))
    pg = r["scored"]["PostgreSQL"]
    assert pg["ddl_refused"] == 0
    assert all(r["scored"][e]["ddl_refused"] == r["meta"]["twin_tables"] for e in r["scored"] if e != "PostgreSQL")
    assert pg["queries"]["as declared, unquoted"]["wrong"] > 0
    assert all(r["scored"][e]["queries"]["as declared, quoted"]["error"] == 0
               for e in r["scored"] if e != "PostgreSQL")
