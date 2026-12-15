"""The findings the README states, asserted against the engine (real readers, counted I/O)."""

from __future__ import annotations

import os
import tempfile

import explore as E
import pytest

FULL, HOUR = "SUM(amount) (one column)", "one hour by event_ts"


@pytest.fixture(scope="module")
def r() -> dict:
    return E.run(230, timing=False)["layouts"]


def test_counter_sees_every_file_in_both_readers() -> None:
    """A verifier tested against passing: a full read of 64 files must open all 64 in both readers. If DuckDB slipped
    back to its native reader, files would be 0 and small files would look free."""
    root = os.path.join(tempfile.mkdtemp(), "t")
    E.write_layout(E.make_events(7), 64, E.ROWS, root)
    for rd in E.READERS:
        assert E.count(rd, FULL, root)["files"] == 64, rd


def test_two_reads_per_file(r: dict) -> None:
    for lay in ("8 files", "64 files", "512 files", "4,096 files"):
        assert r[lay]["q"][FULL]["duckdb"]["calls"] == 2 * r[lay]["files"], lay


def test_every_answer_is_correct(r: dict) -> None:
    assert all(m["ok"] for v in r.values() for q in v["q"].values() for m in q.values())


def test_compaction_costs_about_one_full_query(r: dict) -> None:
    sm, bg = r["4,096 files"]["q"][FULL]["duckdb"], r["8 files"]["q"][FULL]["duckdb"]
    be = E.break_even(sm["remote"], bg["remote"], 4096, sm["calls"], 8)
    assert be["queries"] == 2


def test_one_row_group_reads_more_for_an_hour(r: dict) -> None:
    one = r["1 file, 1 row group"]["q"][HOUR]["duckdb"]["bytes"]
    eight = r["1 file, 8 row groups"]["q"][HOUR]["duckdb"]["bytes"]
    assert one / eight > 5


def test_small_files_take_more_disk(r: dict) -> None:
    assert r["4,096 files"]["bytes_on_disk"] > 1.5 * r["8 files"]["bytes_on_disk"]
