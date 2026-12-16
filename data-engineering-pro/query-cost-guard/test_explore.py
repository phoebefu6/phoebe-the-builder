"""The findings the README states, asserted against the engine (real plans, counted I/O)."""

from __future__ import annotations

import os
import tempfile

import explore as E
import pytest

PLAN, KEYS = "plan + footers", "plan + footers + keys"


@pytest.fixture(scope="module")
def q() -> dict:
    return E.run(231)["q"]


def test_counter_sees_a_full_read() -> None:
    """A verifier tested against passing: a full export must count at least every byte on disk. If DuckDB slipped back
    to its native reader the count would be 0 and every query would look free."""
    root = tempfile.mkdtemp()
    E.write_tables(root, 7)
    assert E.measure(root, "SELECT * FROM events")["bytes"] >= E.footers(root)["file"]
    assert os.path.isdir(root)


def test_plan_guard_never_under_calls(q: dict) -> None:
    assert all(v["est"][PLAN] > v["usd"] - 0.01 for v in q.values())
    assert E.score(q)[PLAN]["missed_over"] == []


def test_plan_guard_is_exact_when_nothing_is_skipped_at_run_time(q: dict) -> None:
    for n in ("total revenue", "one day, all columns", "SELECT * in a CTE", "AND/OR without brackets", "text search"):
        assert abs(q[n]["est"][PLAN] - q[n]["usd"]) < 0.01, n


def test_bytes_do_not_see_a_runaway_join(q: dict) -> None:
    for n in ("self-join on customer", "one-day cross join"):
        assert q[n]["explodes"] and not q[n]["over"] and not q[n]["refuse"][PLAN] and q[n]["refuse"][KEYS], n


def test_style_rules_let_money_through(q: dict) -> None:
    s = E.score(q)
    assert [len(s[g]["missed_over"]) for g in E.GUARDS[:3]] == [5, 2, 4]


def test_key_rule_on_join_shapes() -> None:
    j = E.unkeyed_join
    assert not j("SELECT 1 FROM events e JOIN customers c ON e.customer_id = c.customer_id")
    assert not j("SELECT 1 FROM events e JOIN customers c USING (customer_id)")
    assert not j("SELECT 1 FROM events e, customers c WHERE e.customer_id = c.customer_id")
    assert j("SELECT 1 FROM events a, events b")
    assert j("SELECT 1 FROM events a JOIN events b ON a.event_id > b.event_id"), "a range join is not keyed"
    assert j("SELECT 1 FROM events a JOIN events b ON a.event_id = b.event_id OR a.amount = b.amount")
