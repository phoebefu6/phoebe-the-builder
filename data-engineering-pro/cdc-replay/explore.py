"""The replay double-counted: one change-data-capture log, two sinks, nine appliers, in real SQLite.

A fictional bank's account table emits change events (create / update / delete, full after-image plus the amount
that moved). Delivery is at-least-once: some events fail and come back later from a retry queue (after newer events
for the same account), ops re-sends one archived hour at the end of the day, and the consumer crashes and restarts
from its last committed offset. Two sinks read the log: a MIRROR of current balances and a LEDGER that sums the
amounts. Every applier is SQL run in SQLite; the atomic consumer really does BEGIN / ROLLBACK. Every value fictional.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

Event = Dict[str, Any]  # event_id, lsn, account, op (c/u/d), balance (after-image), amount (money moved)


def make_events(rng: np.random.Generator, n_accounts: int = 2000, n_events: int = 20000) -> List[Event]:
    """The source of truth, in commit (LSN) order. 3% of updates are deletes; a deleted account is re-opened 1/3
    of the time (a legitimate create after a delete)."""
    live: Dict[int, int] = {}
    dead: List[int] = []
    out: List[Event] = []
    nxt = 0
    for lsn in range(1, n_events + 1):
        r = rng.random()
        if (r < 0.10 or not live) and nxt < n_accounts:
            a, op = nxt, "c"
            nxt += 1
        elif r < 0.11 and dead:
            a, op = dead.pop(int(rng.integers(len(dead)))), "c"
        elif r < 0.14:
            a, op = int(rng.choice(list(live))), "d"
        else:
            a, op = int(rng.choice(list(live))), "u"
        if op == "c":
            amt = int(rng.integers(100, 5000))
            live[a] = amt
            bal = amt
        elif op == "u":
            amt = int(rng.integers(-300, 600))
            live[a] += amt
            bal = live[a]
        else:
            amt, bal = 0, live.pop(a)
            dead.append(a)
        out.append({"event_id": lsn, "lsn": lsn, "account": a, "op": op, "balance": bal, "amount": amt})
    return out


def truth(events: List[Event]) -> Tuple[Dict[int, int], Dict[int, int]]:
    """Mirror truth (current balance of every open account) and ledger truth (sum of amounts per account)."""
    mirror: Dict[int, int] = {}
    ledger: Dict[int, int] = {}
    for e in events:
        if e["op"] == "d":
            mirror.pop(e["account"], None)
        else:
            mirror[e["account"]] = e["balance"]
        ledger[e["account"]] = ledger.get(e["account"], 0) + e["amount"]
    return mirror, ledger


HAZARDS = ["retry queue", "ops replay", "consumer crash"]


def make_log(rng: np.random.Generator, events: List[Event], retry: bool, replay: bool) -> List[Tuple[Event, str]]:
    """What the topic actually holds. Retry queue: 2% of events fail first time and come back 500-5,000 messages
    later (after newer events for the same account). Ops replay: one archived hour (1,000 events) re-sent at the end."""
    log: List[Tuple[Event, str]] = []
    late: List[Tuple[int, Event]] = []
    for i, e in enumerate(events):
        if retry and rng.random() < 0.02:
            late.append((i + int(rng.integers(500, 5001)), e))
        else:
            log.append((e, "original"))
        while late and late[0][0] <= i:
            log.append((late.pop(0)[1], "retry"))
        late.sort(key=lambda x: x[0])
    log += [(e, "retry") for _, e in late]
    if replay:
        start = int(rng.integers(0, len(events) - 1000))
        log += [(e, "ops replay") for e in events[start:start + 1000]]
    return log


# --- appliers: SQL statements per sink ----------------------------------------------------------------------
MIRROR_DDL = "CREATE TABLE m (account INTEGER PRIMARY KEY, balance INTEGER, lsn INTEGER, deleted INTEGER DEFAULT 0)"
LEDGER_DDL = ("CREATE TABLE s (account INTEGER PRIMARY KEY, total INTEGER);"
              "CREATE TABLE hw (account INTEGER PRIMARY KEY, lsn INTEGER);"
              "CREATE TABLE seen (event_id INTEGER PRIMARY KEY, seq INTEGER)")


def m_blind(con: sqlite3.Connection, e: Event, seq: int) -> None:
    if e["op"] == "d":
        con.execute("DELETE FROM m WHERE account = ?", (e["account"],))
    else:
        con.execute("INSERT INTO m (account, balance, lsn) VALUES (?, ?, ?) ON CONFLICT(account) DO UPDATE "
                    "SET balance = excluded.balance, lsn = excluded.lsn", (e["account"], e["balance"], e["lsn"]))


def m_guarded(con: sqlite3.Connection, e: Event, seq: int) -> None:
    """Apply only if newer than the stored row. A delete removes the row, and the guard with it."""
    if e["op"] == "d":
        con.execute("DELETE FROM m WHERE account = ? AND lsn < ?", (e["account"], e["lsn"]))
    else:
        con.execute("INSERT INTO m (account, balance, lsn) VALUES (?, ?, ?) ON CONFLICT(account) DO UPDATE "
                    "SET balance = excluded.balance, lsn = excluded.lsn WHERE excluded.lsn > m.lsn",
                    (e["account"], e["balance"], e["lsn"]))


def m_tombstone(con: sqlite3.Connection, e: Event, seq: int) -> None:
    """Guarded, and a delete keeps the row as a tombstone carrying its LSN."""
    con.execute("INSERT INTO m (account, balance, lsn, deleted) VALUES (?, ?, ?, ?) ON CONFLICT(account) DO UPDATE "
                "SET balance = excluded.balance, lsn = excluded.lsn, deleted = excluded.deleted "
                "WHERE excluded.lsn > m.lsn", (e["account"], e["balance"], e["lsn"], int(e["op"] == "d")))


def _add(con: sqlite3.Connection, e: Event) -> None:
    con.execute("INSERT INTO s (account, total) VALUES (?, ?) ON CONFLICT(account) DO UPDATE "
                "SET total = total + excluded.total", (e["account"], e["amount"]))


def s_naive(con: sqlite3.Connection, e: Event, seq: int) -> None:
    _add(con, e)


def s_highwater(con: sqlite3.Connection, e: Event, seq: int) -> None:
    """Skip anything at or below the account's highest LSN seen: the mirror's guard, reused on a sum."""
    row = con.execute("SELECT lsn FROM hw WHERE account = ?", (e["account"],)).fetchone()
    if row and e["lsn"] <= row[0]:
        return
    con.execute("INSERT INTO hw VALUES (?, ?) ON CONFLICT(account) DO UPDATE SET lsn = excluded.lsn",
                (e["account"], e["lsn"]))
    _add(con, e)


def s_dedupe(window: Optional[int]):
    """Idempotency key: remember event ids; with a window, forget ids seen more than `window` messages ago."""

    def apply(con: sqlite3.Connection, e: Event, seq: int) -> None:
        if window is not None:
            con.execute("DELETE FROM seen WHERE seq < ?", (seq - window,))
        if con.execute("INSERT OR IGNORE INTO seen VALUES (?, ?)", (e["event_id"], seq)).rowcount == 1:
            _add(con, e)

    return apply


APPLIERS = {
    "mirror: blind upsert": ("mirror", m_blind, False),
    "mirror: blind upsert, atomic offsets": ("mirror", m_blind, True),
    "mirror: LSN-guarded upsert": ("mirror", m_guarded, False),
    "mirror: guarded + tombstones": ("mirror", m_tombstone, False),
    "ledger: add every message": ("ledger", s_naive, False),
    "ledger: add, atomic offsets": ("ledger", s_naive, True),
    "ledger: LSN high-water mark": ("ledger", s_highwater, False),
    "ledger: dedupe ids, 1,000-msg window": ("ledger", s_dedupe(1000), False),
    "ledger: dedupe ids, keep all": ("ledger", s_dedupe(None), False),
}


def consume(log: List[Tuple[Event, str]], apply, sink: str, atomic: bool, crashes: List[int],
            commit_every: int = 500) -> Dict[str, Any]:
    """Run one consumer over the log. Offsets are committed every `commit_every` messages; a crash at a log position
    restarts from the last committed offset. Non-atomic: sink writes autocommit, so the redone messages are applied
    twice. Atomic: sink writes and the offset share one transaction, so a crash really ROLLBACKs."""
    con = sqlite3.connect(":memory:", isolation_level=None)
    con.executescript(MIRROR_DDL if sink == "mirror" else LEDGER_DDL)
    pending = sorted(set(crashes))
    committed, i, seq, applied, txns, peak_ids = 0, 0, 0, 0, 0, 0
    if atomic:
        con.execute("BEGIN")
    while i < len(log):
        if pending and i == pending[0]:
            pending.pop(0)
            if atomic:
                con.execute("ROLLBACK")
                con.execute("BEGIN")
            i = committed
            continue
        seq += 1
        apply(con, log[i][0], seq)
        applied += 1
        i += 1
        if i % commit_every == 0:
            if atomic:
                con.execute("COMMIT")
                txns += 1
                con.execute("BEGIN")
            committed = i
        if sink == "ledger" and i % 250 == 0:
            peak_ids = max(peak_ids, con.execute("SELECT COUNT(*) FROM seen").fetchone()[0])
    if atomic:
        con.execute("COMMIT")
        txns += 1
    if sink == "mirror":
        rows = con.execute("SELECT account, balance FROM m WHERE deleted = 0").fetchall()
    else:
        rows = con.execute("SELECT account, total FROM s").fetchall()
        peak_ids = max(peak_ids, con.execute("SELECT COUNT(*) FROM seen").fetchone()[0])
    con.close()
    return {"state": dict(rows), "applied": applied, "transactions": txns, "ids_held": peak_ids}


def score_mirror(state: Dict[int, int], want: Dict[int, int]) -> Dict[str, int]:
    return {"stale": sum(a in want and state[a] != want[a] for a in state),
            "zombie": sum(a not in want for a in state),
            "missing": sum(a not in state for a in want)}


def score_ledger(state: Dict[int, int], want: Dict[int, int]) -> Dict[str, int]:
    over = sum(max(state.get(a, 0) - want[a], 0) for a in want)
    under = sum(max(want[a] - state.get(a, 0), 0) for a in want)
    return {"accounts_wrong": sum(state.get(a, 0) != want[a] for a in want), "over": over, "under": under}


def run(seed: int, hazards: Tuple[str, ...] = tuple(HAZARDS), appliers: Optional[List[str]] = None) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    events = make_events(rng)
    want_m, want_s = truth(events)
    log = make_log(rng, events, "retry queue" in hazards, "ops replay" in hazards)
    crashes = sorted(int(x) for x in rng.choice(len(log), 8, replace=False)) if "consumer crash" in hazards else []
    out: Dict[str, Any] = {"events": len(events), "log": len(log), "crashes": len(crashes),
                           "kinds": {k: sum(1 for _, x in log if x == k) for k in ("original", "retry", "ops replay")},
                           "true_total": sum(want_s.values()), "open_accounts": len(want_m), "appliers": {}}
    for name in appliers or list(APPLIERS):
        sink, fn, atomic = APPLIERS[name]
        r = consume(log, fn, sink, atomic, crashes)
        sc = score_mirror(r["state"], want_m) if sink == "mirror" else score_ledger(r["state"], want_s)
        out["appliers"][name] = {**sc, "applied": r["applied"], "transactions": r["transactions"],
                                 "ids_held": r["ids_held"]}
    return out


def window_sweep(seed: int, windows: List[Optional[int]]) -> Dict[str, Dict[str, int]]:
    """Exactly-once cost: ids held by the dedupe table against the money still double-counted."""
    rng = np.random.default_rng(seed)
    events = make_events(rng)
    _, want_s = truth(events)
    log = make_log(rng, events, True, True)
    crashes = sorted(int(x) for x in rng.choice(len(log), 8, replace=False))
    out = {}
    for w in windows:
        r = consume(log, s_dedupe(w), "ledger", False, crashes)
        sc = score_ledger(r["state"], want_s)
        out["keep all" if w is None else f"{w:,}"] = {**sc, "ids_held": r["ids_held"]}
    return out
