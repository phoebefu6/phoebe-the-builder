"""Engine checks on hand-built tables where the right answer is known."""

from __future__ import annotations

import explore as E
import pandas as pd

TIED = pd.DataFrame({"rep_id": range(6), "deals": [9, 8, 7, 7, 7, 1]})


def test_boundary_and_split_on_a_known_tie() -> None:
    b = E.boundary(TIED, 3)
    assert b == {"value": 7.0, "above": 2, "tied": 3, "seats": 1}
    s = E.split_board(TIED, 3)
    assert s["in"] == [0, 1] and s["row_order"] == [2, 3, 4] and s["out"] == [5]


def test_rank_returns_every_tied_row_and_limit_returns_n() -> None:
    assert sorted(E.top_n(TIED, "duck_rank", 3)) == [0, 1, 2, 3, 4]
    assert len(E.top_n(TIED, "duck_dense_rank", 3)) == 5
    for k in ("duck_limit", "duck_row_number", "sqlite_limit", "pandas_nlargest", "pandas_head", "duck_tiebreak"):
        assert len(E.top_n(TIED, k, 3)) == 3, k


def test_tiebreak_is_order_proof() -> None:
    assert len(set(E.reload_sets(TIED, "duck_tiebreak", 8))) == 1
    assert E.top_n(TIED.iloc[::-1], "duck_tiebreak", 3) == [0, 1, 2]


def test_fewer_rows_than_n() -> None:
    small = TIED.head(2)
    assert E.boundary(small, 3)["seats"] == 0 and E.split_board(small, 3)["row_order"] == []
    assert len(E.top_n(small, "duck_rank", 3)) == 2


def test_tiebreak_pagination_is_exact() -> None:
    p = E.paginate(E.big_board(20_000, levels=50), 100, 5, threads=2, tiebreak=True)
    assert p["duplicates"] == 0 and p["never_shown"] == 0
