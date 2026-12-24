"""Engine checks on small columns where the right answer is known by hand."""

from __future__ import annotations

import math

import explore as E
import numpy as np
import pytest

LINEAR = ("duck_cont", "pandas", "std_inclusive", "arrow")


def test_even_column_has_three_medians() -> None:
    q = E.read_all(np.array([1.0, 2.0, 10.0, 11.0]), 0.5)
    for k in LINEAR + ("std_default",):
        assert q[k] == pytest.approx(6.0), k
    assert q["duck_disc"] == 2.0 and q["sqlite_offset"] == 10.0 and q["polars"] == 10.0


def test_odd_column_has_one_median() -> None:
    q = E.read_all(np.array([5.0, 1.0, 9.0, 3.0, 7.0]), 0.5)
    assert set(round(v, 6) for v in q.values()) == {5.0}


def test_linear_readers_are_type_7_and_stdlib_default_is_type_6_inside_the_range() -> None:
    x = E.column(np.random.default_rng(1), 57)
    for p in (0.5, 0.9, 0.95):
        q, t = E.read_all(x, p), E.by_type(x, p)
        for k in LINEAR:
            assert q[k] == pytest.approx(t[7]), k
        assert q["std_default"] == pytest.approx(t[6])
        assert q["duck_disc"] == pytest.approx(t[1])


def test_type3_ties_go_to_the_even_position() -> None:
    assert [float(E.type3(np.arange(1.0, n + 1), 0.5)) for n in (3, 5, 7, 9)] == [2, 2, 4, 4]
    x = np.array([[3.0, 1.0, 2.0], [30.0, 10.0, 20.0]])
    assert E.type3(x, 0.5, 1).tolist() == [2.0, 20.0]


def test_default_stdlib_can_exceed_the_maximum() -> None:
    assert E.read_all(np.array(E.SMALL), 0.95)["std_default"] == pytest.approx(107.25)
    assert E.read_all(np.array(E.SMALL), 0.95)["std_default"] > max(E.SMALL)


def test_named_medians_nan_and_decimal() -> None:
    m = E.median_calls(np.array(E.SMALL))
    assert m["polars  median()"] == 31 and m["polars  quantile(0.5)"] == 38
    n = E.nan_medians([1.0, 2.0, 3.0, 4.0] + [float("nan")] * 3)
    assert math.isnan(n["NumPy   median"]) and n["pandas  median"] == 2.5 and n["DuckDB  median"] == 4.0
    assert E.decimal_medians("10.01", "10.02") == {"DECIMAL(10,2)": "10.01", "DOUBLE": "10.015"}


def test_too_short_column_is_refused() -> None:
    with pytest.raises(ValueError):
        E.read_all(np.array([1.0]), 0.5)
