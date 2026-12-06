"""The findings the README states, asserted against the real tools (servers skipped when unavailable)."""

from __future__ import annotations

import explore as E
import numpy as np
import pytest


def out(eng: E.Engine, label: str) -> str:
    _, op, ty, v = next(p for p in E.PROBES if p[0] == label)
    return E.probe(eng, op, ty, v)["outcome"]


def test_classifier() -> None:
    assert E.classify(-(2**31), 2**31, "int32") == "wrap"
    assert E.classify(2**31 - 1, 3 * 10**9, "int32") == "saturate"
    assert E.classify(0, None, "int64") == "invented"
    assert E.classify(ValueError("x"), 1, "int32") == "error"
    assert E.classify(E.NA(), 1, "int32") == "n/a"
    assert E.classify(2**31, 2**31, "int32") == "exact"


def test_store_disagrees_on_one_value() -> None:
    lab = "int32 <- 2,147,483,648"
    assert out(E.Numpy(), lab) == "wrap"
    assert out(E.Pandas(), lab) == "wrap"
    assert out(E.Polars(strict=False), lab) == "null"
    assert out(E.Arrow(), lab) == "error"
    assert out(E.DuckDB(), lab) == "error"
    assert out(E.SQLite(), lab) == "exact"


def test_pyarrow_refuses_the_cast_but_wraps_the_add() -> None:
    a = E.Arrow()
    assert out(a, "int32 <- 2,147,483,648") == "error"
    assert out(a, "int32 max + 1") == "wrap"
    assert out(E.Arrow(checked=True), "int32 max + 1") == "error"
    assert out(E.Arrow(checked=True), "sum of int64 past 2^63") == "wrap"


def test_polars_sum_keeps_int32() -> None:
    assert out(E.Polars(), "sum of int32 past 2^31") == "wrap"
    assert out(E.Numpy(), "sum of int32 past 2^31") == "exact"
    assert out(E.Pandas(), "sum of int32 past 2^31") == "exact"


def test_numpy_invents_zero_for_nan_with_a_warning() -> None:
    p = E.probe(E.Numpy(), "fstore", "int64", E.NAN)
    assert p["outcome"] == "invented" and p["raw"] == 0 and p["warned"]


def test_scenario_counts_follow_the_sites_over_the_limit() -> None:
    sites, vals = E.make_clicks(np.random.default_rng(221))
    pl = E.scenario(E.Polars(), sites, vals)
    over = pl["over"]
    assert over == 67
    assert pl["total"] == {"exact": 300 - over, "wrap": over}
    assert pl["running"]["went_negative"] == over
    assert E.scenario(E.Numpy(), sites, vals)["load"] == {"exact": 300 - over, "wrap": over}
    assert E.scenario(E.DuckDB(), sites, vals)["load"] == {"error (whole load)": 300}
    assert E.scenario(E.Struct(), sites, vals)["load"] == {"exact": 300 - over, "error": over}


@pytest.fixture(scope="module")
def servers():
    pytest.importorskip("pgserver")
    import os

    if not os.path.exists(E.MYSQLD):
        pytest.skip("no mysqld")
    pg = E.Postgres()
    srv = E.MySQLServer()
    engs = [pg, E.MySQL(srv, strict=True), E.MySQL(srv, strict=False)]
    yield {e.name: e for e in engs}
    E.stop_engines(engs)


def test_mysql_mode_decides_refuse_or_clamp(servers) -> None:
    lab = "int32 <- 2,147,483,648"
    assert out(servers["MySQL strict"], lab) == "error"
    p = E.probe(servers["MySQL sql_mode=''"], "store", "int32", 2**31)
    assert p["outcome"] == "saturate" and p["raw"] == 2**31 - 1 and p["warned"]
    assert servers["MySQL strict"].run("SELECT CAST(-1 AS UNSIGNED)")[0][0] == 2**64 - 1


def test_postgres_refuses_everything_out_of_range(servers) -> None:
    pg = servers["PostgreSQL"]
    for lab in ("int32 <- 2,147,483,648", "int64 <- NaN (float)", "int32 max + 1"):
        assert out(pg, lab) == "error", lab
    assert out(pg, "sum of int64 past 2^63") == "exact"
