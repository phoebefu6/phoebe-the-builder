"""Engine checks on changes where the right answer is known by hand."""

from __future__ import annotations

import math

import explore as E
import numpy as np


def one(name: str, o: float, n: float) -> float:
    return float(E.convention(name, [o], [n])[0])


def test_positive_base_agrees_everywhere_but_midpoint() -> None:
    for c in E.CONVENTIONS:
        assert one(c, 40, 50) == (2 / 9 if c == "midpoint" else 0.25), c


def test_negative_base_flips_classic_and_abs_base_repairs_it() -> None:
    assert one("classic", -20, -10) == -0.5 and one("abs_base", -20, -10) == 0.5
    assert one("classic", -20, -40) == 1.0 and one("abs_base", -20, -40) == -1.0
    assert math.isnan(one("not_meaningful", -20, -10))


def test_zero_base() -> None:
    assert one("classic", 0, 50) == math.inf and math.isnan(one("classic", 0, 0))
    assert one("midpoint", 0, 50) == 2.0 and one("midpoint", 0, 5_000_000) == 2.0
    assert one("zero_fill", 0, 50) == 0.0 and one("capped", 0, 50) == E.CAP and one("capped", 1, 50) == E.CAP


def test_real_readers_on_a_zero_base() -> None:
    got = E.read_pair(0, 50)
    assert got["python"] == "ZeroDivisionError"
    assert all(got[k] == math.inf for k in ("numpy", "pandas", "polars", "duckdb"))
    assert got["sqlite_real"] is None and got["sqlite_int"] is None


def test_sqlite_integer_division_truncates() -> None:
    assert E.read_pair(40, 50)["sqlite_int"] == 0.0 and E.read_pair(40, 50)["sqlite_real"] == 0.25
    assert E.read_pair(-20, 30)["sqlite_int"] == -2.0
    assert E.read_pair(0.5, 1)["sqlite_int"] == "not whole numbers"


def test_portfolio_is_seeded_and_traits_survive_a_change_in_moves() -> None:
    a, b = E.portfolio(7), E.portfolio(7)
    assert a.equals(b) and len(a) == 300
    assert set(a["kind"]) == set(E.KINDS)
    assert (a.loc[a["kind"].isin(["new", "dormant"]), "old"] == 0).all() and (a.loc[a["kind"] == "loss", "old"] < 0).all()


def test_classic_is_wrong_on_every_loss_line_that_moved() -> None:
    p = E.portfolio(7)
    loss = p[(p["kind"] == "loss") & (p["new"] != p["old"])]
    v = E.verdicts(E.convention("classic", loss["old"], loss["new"]), loss["old"], loss["new"])
    assert v["wrong_way"] == len(loss) and v["right"] == 0
    v = E.verdicts(E.convention("abs_base", loss["old"], loss["new"]), loss["old"], loss["new"])
    assert v["right"] == len(loss)


def test_consistent_cannot_tell_conventions_apart_on_positive_rows() -> None:
    old, new = np.array([100.0, 200.0]), np.array([110.0, 150.0])
    assert set(E.consistent(old, new, E.convention("classic", old, new))) == set(E.CONVENTIONS) - {"midpoint"}
    old, new = np.array([100.0, -20.0, 0.0]), np.array([110.0, -10.0, 50.0])
    for c in E.CONVENTIONS:
        assert E.consistent(old, new, E.convention(c, old, new)) == [c], c


def test_top10_drops_blanks_and_keeps_row_order_on_ties() -> None:
    v = np.array([np.nan, np.inf, 1.0, np.inf] + [0.5] * 20)
    assert list(E.top10(v)[:3]) == [1, 3, 2] and len(E.top10(v)) == 10
