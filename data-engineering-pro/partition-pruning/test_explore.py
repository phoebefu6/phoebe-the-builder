"""The findings the README states, asserted against the engine (real readers, counted I/O)."""

from __future__ import annotations

import explore as E
import pytest


@pytest.fixture(scope="module")
def r() -> dict:
    return E.run(229)["queries"]


def v(r: dict, q: str, rd: str) -> str:
    return r[q][rd]["verdict"]


def test_counter_sees_every_reader() -> None:
    """A verifier tested against passing: an unfiltered read must open all 180 files in every reader. If DuckDB
    slipped back to its native reader, files would be 0 and every query would look pruned."""
    root, _ = E.make_table(7)
    fs = E.CountingFS()
    for rd in E.READERS:
        assert E._read(rd, root, fs, None)["files"] == 180, rd


def test_function_and_udf_on_partition_column_still_prune(r: dict) -> None:
    for q in ("CAST(dt AS VARCHAR) = ...", "month of dt = March (function)", "dt + 1 day = 5 March (arithmetic)",
              "py_udf(dt) = ... (Python UDF)"):
        assert v(r, q, "duckdb") == "PRUNED", q
    assert v(r, "month of dt = March (function)", "pyarrow") == "PRUNED"


def test_timestamp_filter_opens_every_file_and_adding_dt_fixes_it(r: dict) -> None:
    for rd in E.READERS:
        assert v(r, "event_ts within the day (no dt)", rd) == "SCANNED"
        assert r["event_ts within the day (no dt)"][rd]["files"] == 180
        assert v(r, "event_ts within the day AND dt = ...", rd) == "PRUNED"


def test_text_partition_breaks_join_and_subquery_pruning(r: dict) -> None:
    for q in ("JOIN promo_days ON dt", "dt = (SELECT max(d) FROM promo_days)"):
        assert v(r, q, "duckdb") == "PRUNED"
        assert v(r, q, "duckdb-text") == "SCANNED" and r[q]["duckdb-text"]["files"] == 180
    assert v(r, "dt IN (SELECT d FROM promo_days)", "duckdb-text") == "REFUSED"


def test_unpadded_literal_returns_zero_rows_silently_on_text(r: dict) -> None:
    q = "dt >= '2026-3-1' (no zero pad)"
    assert v(r, q, "duckdb") == "PRUNED"
    for rd in ("duckdb-text", "pyarrow", "pandas"):
        assert v(r, q, rd) == "WRONG" and r[q][rd]["rows"] == 0


def test_date_literal_refused_by_arrow_readers(r: dict) -> None:
    for rd in ("pyarrow", "pandas"):
        assert v(r, "dt = DATE '2026-03-04'", rd) == "REFUSED"


def test_or_with_data_column_and_unsorted_column_scan(r: dict) -> None:
    for rd in E.READERS:
        assert v(r, "dt = ... OR amount > 400", rd) == "SCANNED"
        assert v(r, "customer_id = 1234 (unsorted column)", rd) == "SCANNED"
        assert r["customer_id = 1234 (unsorted column)"][rd]["pct_of_full"] == 100.0
