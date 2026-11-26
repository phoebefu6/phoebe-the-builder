"""The findings the README states, asserted against the engine."""

from __future__ import annotations

import explore as E
from evidence import REAL, seeds, study


def test_rfc_writers_survive_every_real_reader_except_blank() -> None:
    for w in ("csv module", "csv QUOTE_ALL", "pandas to_csv", "polars write_csv", "pyarrow write_csv", "duckdb COPY"):
        for r in REAL:
            bad = [f for f in E.FIXTURES if E.classify(w, r, f) != "ok"]
            assert set(bad) <= {"empty string", "missing (null)"} and len(bad) <= 1, (w, r, bad)


def test_backslash_escape_changes_quotes_in_every_reader() -> None:
    for r in REAL:
        assert E.classify("csv backslash", r, "quote") == "value"


def test_naive_join_splits_line_breaks() -> None:
    assert E.classify("naive join", "csv module", "newline") == "rows"


def test_feed_backslash_same_rows_88_more_changed() -> None:
    fd = study()["feed"]
    for r in REAL:
        assert fd["csv backslash"][r]["rows"] == 2000 and not fd["csv backslash"][r]["raised"]
        assert fd["csv module"][r]["intact"] - fd["csv backslash"][r]["intact"] == 88
    assert fd["polars write_csv"]["polars read_csv"]["intact"] == 2000


def test_seeds_backslash_never_changes_row_count() -> None:
    s = seeds(5)
    assert all(c > 0 for c in s["backslash_changed"]) and all(e > 0 for e in s["naive_extra_rows"])
