"""The engine: the clean fixture is exact for every builder, and each hazard breaks the builders it should."""

from __future__ import annotations

import explore as E
import pandas as pd
import pytest

N = 400


@pytest.fixture(scope="module")
def full():
    w = E.make_world(11, n=N)
    return w, {n: E.score(E.build(n, w), w) for n in E.NAMES}


def test_clean_history_is_exact_for_every_builder() -> None:
    for name, s in E.study(11, (), n=N).items():
        assert s["versions lost"] == 0 and s["wrong as-of answers"] == 0 and s["rows"] == s["true versions"], name


def test_truth_scores_zero_against_itself(full) -> None:
    w, _ = full
    s = E.score(w["truth"], w)
    assert s["versions lost"] == 0 and s["wrong as-of answers"] == 0 and s["customers with a wrong current row"] == 0


def test_only_the_event_time_rebuild_matches_with_every_hazard(full) -> None:
    _, got = full
    exact = [n for n, s in got.items() if s["versions lost"] == 0 and s["wrong as-of answers"] == 0]
    assert exact == ["events, rebuild by event time"]
    assert got[exact[0]]["rows"] == got[exact[0]]["true versions"]


def test_sql_not_equal_misses_null_changes_and_pandas_invents_them() -> None:
    got = E.study(11, ("nulls",), n=N)
    assert got["snapshot diff, SQL <>"]["versions lost"] > 0
    assert got["snapshot diff, pandas !="]["rows minus true versions"] > 10 * got["snapshot diff, pandas !="]["true versions"]
    assert got["snapshot diff, pandas !="]["wrong as-of answers"] == 0
    assert got["snapshot diff, null-safe + deletes"]["wrong as-of answers"] == 0
    assert bool((pd.Series([None], dtype=object) != pd.Series([None], dtype=object)).iloc[0])


def test_snapshots_lose_same_day_versions_but_no_end_of_day_answer() -> None:
    w = E.make_world(11, ("same-day changes",), n=N)
    hidden = E.shape(w)["versions that never reach an end of day"]
    assert hidden > 0
    for name in E.SNAPSHOT_BUILDERS:
        s = E.score(E.build(name, w), w)
        assert s["versions lost"] == hidden and s["wrong as-of answers"] == 0, name


def test_late_events_break_close_current_and_dropping_them_loses_versions() -> None:
    got = E.study(11, ("late events",), n=2000)
    assert got["events, close-current at event time"]["customers with a wrong current row"] > 0
    assert got["events, close-current, drop late"]["customers with a wrong current row"] == 0
    assert got["events, close-current, drop late"]["versions lost"] > 0
    assert got["events, rebuild by event time"]["wrong as-of answers"] == 0


def test_replay_adds_rows_only_to_builders_without_a_guard() -> None:
    got = E.study(11, ("replayed batch",), n=N)
    assert got["events, close-current at event time"]["rows minus true versions"] > 0
    assert got["events, close-current, drop late"]["rows minus true versions"] == 0
    assert all(s["wrong as-of answers"] == 0 for s in got.values())


def test_deletes_stay_current_unless_the_builder_closes_them() -> None:
    got = E.study(11, ("deletes",), n=N)
    assert got["snapshot diff, SQL <>"]["customers with a wrong current row"] > 0
    assert got["snapshot diff, null-safe + deletes"]["customers with a wrong current row"] == 0


def test_same_seed_same_world() -> None:
    assert E.make_world(5, n=100)["events"] == E.make_world(5, n=100)["events"]
