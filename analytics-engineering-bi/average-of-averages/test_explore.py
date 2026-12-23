"""Engine checks on hand-built tables where the right answer is known."""

from __future__ import annotations

import math

import explore as E
import pandas as pd
import pytest


def table(visits: list, orders: list) -> pd.DataFrame:
    d = pd.DataFrame({"visits": visits, "orders": orders})
    d["store"], d["format"] = range(len(d)), "x"
    d["rate"] = d.orders / d.visits.where(d.visits > 0)
    return d


def test_known_table_with_a_closed_row() -> None:
    r = E.read_all(table([900, 100, 0], [90, 50, 0]))  # 10% of 900, 50% of 100, closed
    assert r["duck_ratio"] == pytest.approx(0.14) and r["duck_weighted"] == pytest.approx(0.14)
    for k in ("duck_avg", "sqlite_avg", "pandas_margin", "duck_avg_store"):
        assert r[k] == pytest.approx(0.30), k
    assert r["duck_avg_zero"] == pytest.approx(0.20)
    assert r["sqlite_ratio"] == 0 and math.isnan(r["np_visits"])


def test_no_closed_row_makes_numpy_weighting_correct() -> None:
    assert E.read_all(table([900, 100], [90, 50]))["np_visits"] == pytest.approx(0.14)


def test_equal_sizes_have_no_gap_and_identity_holds() -> None:
    assert E.gap_identity(table([100, 100, 100], [10, 20, 60]))[0] == pytest.approx(0)
    a, b = E.gap_identity(E.make_month(3))
    assert a == pytest.approx(b, abs=1e-12) and a > 0.01


def test_same_stores_on_different_days() -> None:
    a, b = E.make_month(5), E.make_month(5, days_seed=1)
    ra, rb = (x.groupby("store")[["orders", "visits"]].sum() for x in (a, b))
    assert not a.visits.equals(b.visits)
    assert ((ra.orders / ra.visits).corr(rb.orders / rb.visits)) > 0.95


def test_berkeley_counts_match_the_published_totals() -> None:
    d = E.berkeley()
    assert (d.ma.sum(), d.men_n.sum(), d.wa.sum(), d.women_n.sum()) == (1198, 2691, 557, 1835)
    gaps = [w - m for m, w in E.berkeley_totals().values()]
    assert gaps[0] < 0 < gaps[1] and gaps[2] > 0
