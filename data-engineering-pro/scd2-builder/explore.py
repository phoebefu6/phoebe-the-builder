"""SCD2 builders against one fictional customer history.

A generator writes the true version history of a customer dimension, then delivers it two ways: nightly snapshots
and a change-event feed. Seven builders turn a delivery into a type-2 dimension. Each result is scored against the
truth: versions lost, row count against the truth, wrong current values, overlapping rows and wrong point-in-time answers.

The two SQL builders run in a real SQLite database and the pandas builder uses real pandas comparisons, so the
NULL behaviour is the engine's own. All customers, cities and phone numbers are made up.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

DAYS = 120
LAST_BATCH = DAYS + 5
DAY = 1440
INF = 10**9
TIERS = ["bronze", "silver", "gold"]
CITIES = ["Avon", "Brill", "Corby", "Dunmow", "Elstow", "Frome", "Goole", "Hythe"]
HAZARDS = ["same-day changes", "nulls", "late events", "replayed batch", "missed nightly run", "deletes"]
SNAPSHOT_BUILDERS = ["snapshot diff, SQL <>", "snapshot diff, pandas !=", "snapshot diff, null-safe + deletes"]
EVENT_BUILDERS = ["events, stamped at load time", "events, close-current at event time",
                  "events, close-current, drop late", "events, rebuild by event time"]
NAMES = SNAPSHOT_BUILDERS + EVENT_BUILDERS
Row = Tuple[int, str, str, Optional[str], int, int]  # cust, tier, city, phone, valid_from, valid_to


def make_world(seed: int, hazards: Tuple[str, ...] = tuple(HAZARDS), n: int = 2000) -> Dict[str, Any]:
    """True history plus the two deliveries. Each hazard is switched on by name; with none, every builder is exact."""
    rng = np.random.default_rng(seed)
    on = set(hazards)
    events: List[Tuple[int, int, str, str, str, Optional[str], int]] = []  # cust, ts, op, tier, city, phone, arrival
    truth: List[Row] = []

    def phone() -> str:
        return f"555-{int(rng.integers(0, 10**4)):04d}"

    for c in range(n):
        state = [str(rng.choice(TIERS)), str(rng.choice(CITIES)), None if "nulls" in on and rng.random() < 0.3 else phone()]
        k = min(int(rng.poisson(1.5)), 20)
        days = sorted(int(d) for d in rng.choice(np.arange(1, DAYS + 1), size=k, replace=False))
        plan: List[Tuple[int, str]] = []
        for d in days:
            m = int(rng.integers(0, 1300))
            plan.append((d * DAY + m, "change"))
            if "same-day changes" in on and rng.random() < 0.25:
                plan.append((d * DAY + m + int(rng.integers(1, 120)), "revert" if rng.random() < 0.5 else "change"))
        if "deletes" in on and rng.random() < 0.06:
            dd = int(rng.integers(10, DAYS - 20))
            plan.append((dd * DAY + 1420, "delete"))
            if rng.random() < 0.5:
                plan.append(((dd + int(rng.integers(3, 20))) * DAY + 1421, "insert"))
        plan.sort()
        hist: List[Tuple[int, Optional[Tuple[str, str, Optional[str]]]]] = [(0, tuple(state))]  # type: ignore[list-item]
        alive, prev = True, list(state)
        for ts, kind in plan:
            if kind == "delete":
                alive = False
                hist.append((ts, None))
                op = "D"
            elif kind == "insert":
                alive = True
                hist.append((ts, tuple(state)))  # type: ignore[arg-type]
                op = "I"
            elif not alive:
                continue
            else:
                before = list(state)
                if kind == "revert" and prev != state:
                    state = list(prev)
                else:
                    a = int(rng.choice(3, p=[0.4, 0.3, 0.3]))
                    if a == 0:
                        state[0] = str(rng.choice([t for t in TIERS if t != state[0]]))
                    elif a == 1:
                        state[1] = str(rng.choice([t for t in CITIES if t != state[1]]))
                    elif "nulls" in on and state[2] is not None and rng.random() < 0.4:
                        state[2] = None
                    else:
                        state[2] = phone()
                        while state[2] == before[2]:
                            state[2] = phone()
                prev = before
                hist.append((ts, tuple(state)))  # type: ignore[arg-type]
                op = "U"
            day = ts // DAY
            lag = int(rng.integers(1, 6)) if "late events" in on and rng.random() < 0.08 else 0
            events.append((c, ts, op, state[0], state[1], state[2], day + lag))
        for (ts, st), nxt in zip(hist, hist[1:] + [(INF, None)]):
            if st is not None:
                truth.append((c, st[0], st[1], st[2], ts, nxt[0]))

    codes: Dict[Tuple[Any, ...], int] = {}
    cnt, code = day_matrix(truth, n, codes)
    back = {v: k for k, v in codes.items()}
    snapshots = {d: [(c,) + back[int(code[c, d])] for c in np.nonzero(cnt[:, d])[0].tolist()] for d in range(1, DAYS + 1)}
    return {"n": n, "seed": seed, "hazards": tuple(hazards), "events": events, "truth": truth, "snapshots": snapshots,
            "codes": codes, "cnt": cnt, "code": code,
            "skip": {33, 34, 77} if "missed nightly run" in on else set(),
            "replay": {40, 80} if "replayed batch" in on else set()}


def day_matrix(rows: List[Row], n: int, codes: Dict[Tuple[Any, ...], int]) -> Tuple[np.ndarray, np.ndarray]:
    """[customer, day] -> how many rows answer 'as of the end of that day', and the sum of their value codes."""
    cnt = np.zeros((n, DAYS + 2), dtype=np.int64)
    code = np.zeros((n, DAYS + 2), dtype=np.int64)
    for c, tier, city, ph, vf, vt in rows:
        lo = max(1, -(-(vf - (DAY - 1)) // DAY))
        hi = min(DAYS, -(-(vt - (DAY - 1)) // DAY) - 1)
        if lo <= hi:
            k = codes.setdefault((tier, city, ph), len(codes) + 1)
            cnt[c, lo] += 1
            cnt[c, hi + 1] -= 1
            code[c, lo] += k
            code[c, hi + 1] -= k
    return cnt.cumsum(axis=1), code.cumsum(axis=1)


# ---------------------------------------------------------------- snapshot builders

def _runs(world: Dict[str, Any]) -> List[int]:
    """The days the nightly job runs. A replayed day runs twice; a missed day does not run at all."""
    out: List[int] = []
    for d in range(1, DAYS + 1):
        if d not in world["skip"]:
            out += [d, d] if d in world["replay"] else [d]
    return out


def snapshot_sql(world: Dict[str, Any], null_safe: bool) -> List[Row]:
    """The pasted two-statement SCD2 load, run in SQLite. null_safe swaps <> for IS NOT and closes deleted keys."""
    ne = "IS NOT" if null_safe else "<>"
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE dim (cust INT, tier TEXT, city TEXT, phone TEXT, valid_from INT, valid_to INT, is_current INT)")
    db.execute("CREATE INDEX i ON dim (cust, is_current)")
    db.execute("CREATE TABLE stage (cust INT PRIMARY KEY, tier TEXT, city TEXT, phone TEXT)")
    db.executemany("INSERT INTO dim VALUES (?,?,?,?,?,?,1)", [r[:4] + (0, INF) for r in world["truth"] if r[4] == 0])
    for d in _runs(world):
        db.execute("DELETE FROM stage")
        db.executemany("INSERT INTO stage VALUES (?,?,?,?)", world["snapshots"][d])
        db.execute(f"""UPDATE dim SET valid_to = ?, is_current = 0 WHERE is_current = 1 AND EXISTS (
                         SELECT 1 FROM stage s WHERE s.cust = dim.cust
                         AND (s.tier {ne} dim.tier OR s.city {ne} dim.city OR s.phone {ne} dim.phone))""", (d * DAY,))
        if null_safe:
            db.execute("UPDATE dim SET valid_to = ?, is_current = 0 WHERE is_current = 1 "
                       "AND cust NOT IN (SELECT cust FROM stage)", (d * DAY,))
        db.execute("""INSERT INTO dim SELECT s.cust, s.tier, s.city, s.phone, ?, ?, 1 FROM stage s
                      LEFT JOIN dim d ON d.cust = s.cust AND d.is_current = 1 WHERE d.cust IS NULL""", (d * DAY, INF))
    return [tuple(r) for r in db.execute("SELECT cust, tier, city, phone, valid_from, valid_to FROM dim")]  # type: ignore[misc]


def snapshot_pandas(world: Dict[str, Any]) -> List[Row]:
    """The same load as a pandas merge with != on each column. In pandas a missing value is != a missing value."""
    cols = ["cust", "tier", "city", "phone"]
    cur = pd.DataFrame([r[:4] + (0,) for r in world["truth"] if r[4] == 0], columns=cols + ["valid_from"]).astype({"phone": object})
    closed: List[Row] = []
    for d in _runs(world):
        stage = pd.DataFrame(world["snapshots"][d], columns=cols).astype({"phone": object})
        m = cur.merge(stage, on="cust", how="left", suffixes=("", "_s"), indicator=True)
        both = (m["_merge"] == "both").to_numpy()
        changed = both & ((m["tier"] != m["tier_s"]) | (m["city"] != m["city_s"]) | (m["phone"] != m["phone_s"])).to_numpy()
        for r in m[changed].itertuples(index=False):
            closed.append((int(r.cust), r.tier, r.city, None if pd.isna(r.phone) else r.phone, int(r.valid_from), d * DAY))
        new = stage[stage["cust"].isin(set(m.loc[changed, "cust"]) | (set(stage["cust"]) - set(cur["cust"])))].assign(valid_from=d * DAY)
        cur = pd.concat([cur[~changed], new], ignore_index=True)
    out = closed + [(int(r.cust), r.tier, r.city, None if pd.isna(r.phone) else r.phone, int(r.valid_from), INF)
                    for r in cur.itertuples(index=False)]
    return out


# ---------------------------------------------------------------- event builders

def _batches(world: Dict[str, Any]) -> List[Tuple[int, List[Tuple[Any, ...]]]]:
    """Events grouped by the day they arrive, in event order. A replayed day's batch is delivered again the next day."""
    by: Dict[int, List[Tuple[Any, ...]]] = {}
    for e in world["events"]:
        by.setdefault(e[6], []).append(e)
        if e[6] in world["replay"]:
            by.setdefault(e[6] + 1, []).append(e)
    return [(d, sorted(by.get(d, []), key=lambda e: e[1])) for d in range(1, LAST_BATCH + 2)]


def events_close_current(world: Dict[str, Any], stamp: str, drop_late: bool = False) -> List[Row]:
    """Apply each event to the open row: close it, insert the new image. stamp is 'load' or 'event'."""
    open_: Dict[int, List[Any]] = {r[0]: list(r[1:5]) for r in world["truth"] if r[4] == 0}
    last: Dict[int, int] = {c: 0 for c in open_}
    out: List[Row] = []
    for d, batch in _batches(world):
        for c, ts, op, tier, city, ph, _ in batch:
            at = d * DAY if stamp == "load" else ts
            if drop_late and at <= last[c]:
                continue
            last[c] = max(last[c], at)
            if c in open_:
                o = open_.pop(c)
                out.append((c, o[0], o[1], o[2], o[3], at))
            if op != "D":
                open_[c] = [tier, city, ph, at]
    return out + [(c, o[0], o[1], o[2], o[3], INF) for c, o in open_.items()]


def events_rebuild(world: Dict[str, Any]) -> List[Row]:
    """Keep every event once (key: customer, event time, operation), order by event time, derive the intervals."""
    seen: Dict[Tuple[int, int, str], Tuple[Any, ...]] = {}
    for _, batch in _batches(world):
        for e in batch:
            seen[(e[0], e[1], e[2])] = e
    per: Dict[int, List[Tuple[Any, ...]]] = {}
    for e in sorted(seen.values(), key=lambda e: (e[0], e[1])):
        per.setdefault(e[0], []).append(e)
    out: List[Row] = []
    for r in world["truth"]:
        if r[4] != 0:
            continue
        cur: Optional[List[Any]] = list(r[1:5])
        for c, ts, op, tier, city, ph, _ in per.get(r[0], []):
            if cur is not None:
                out.append((c, cur[0], cur[1], cur[2], cur[3], ts))
            cur = None if op == "D" else [tier, city, ph, ts]
        if cur is not None:
            out.append((r[0], cur[0], cur[1], cur[2], cur[3], INF))
    return out


def build(name: str, world: Dict[str, Any]) -> List[Row]:
    if name == NAMES[0]:
        return snapshot_sql(world, null_safe=False)
    if name == NAMES[1]:
        return snapshot_pandas(world)
    if name == NAMES[2]:
        return snapshot_sql(world, null_safe=True)
    if name == NAMES[3]:
        return events_close_current(world, "load")
    if name == NAMES[4]:
        return events_close_current(world, "event")
    if name == NAMES[5]:
        return events_close_current(world, "event", drop_late=True)
    return events_rebuild(world)


# ---------------------------------------------------------------- scoring

def score(rows: List[Row], world: Dict[str, Any]) -> Dict[str, int]:
    truth, n = world["truth"], world["n"]
    have: Dict[Tuple[Any, ...], List[Tuple[int, int]]] = {}
    for r in rows:
        have.setdefault(r[:4], []).append((r[4], r[5]))
    lost = sum(not any(max(vf, t[4]) < min(vt, t[5]) for vf, vt in have.get(t[:4], [])) for t in truth)
    cnt, code = day_matrix(rows, n, world["codes"])
    wrong = (cnt != world["cnt"]) | (code != world["code"])
    wrong = wrong[:, 1 : DAYS + 1]

    def current(rs: List[Row]) -> Dict[int, List[Tuple[Any, ...]]]:
        out: Dict[int, List[Tuple[Any, ...]]] = {}
        for r in rs:
            if r[5] == INF:
                out.setdefault(r[0], []).append(r[1:4])
        return out

    mine, real = current(rows), current(truth)
    return {"rows": len(rows), "true versions": len(truth), "versions lost": int(lost),
            "rows minus true versions": len(rows) - len(truth),
            "customers with a wrong current row": sum(mine.get(c, []) != real.get(c, []) for c in range(n)),
            "customers with overlapping rows": int((cnt[:, 1 : DAYS + 1] > 1).any(axis=1).sum()),
            "customers with a wrong answer on some day": int(wrong.any(axis=1).sum()),
            "wrong as-of answers": int(wrong.sum()), "as-of questions": int(wrong.size)}


def study(seed: int, hazards: Tuple[str, ...] = tuple(HAZARDS), n: int = 2000) -> Dict[str, Dict[str, int]]:
    world = make_world(seed, hazards, n)
    return {name: score(build(name, world), world) for name in NAMES}


def shape(world: Dict[str, Any]) -> Dict[str, int]:
    """What the generated history contains, so the results can be read against it."""
    t = world["truth"]
    ev = world["events"]
    newest: Dict[int, int] = {}
    overtaken = 0
    for e in sorted(ev, key=lambda e: (e[6], e[1])):
        overtaken += e[1] < newest.get(e[0], -1)
        newest[e[0]] = max(newest.get(e[0], -1), e[1])
    return {"customers": world["n"], "true versions": len(t), "change events": len(ev),
            "versions that never reach an end of day": sum(-(-(r[4] - (DAY - 1)) // DAY) > -(-(r[5] - (DAY - 1)) // DAY) - 1 for r in t),
            "versions with a null phone": sum(r[3] is None for r in t),
            "events that arrive late": sum(e[6] > e[1] // DAY for e in ev),
            "late events overtaken by a newer one": int(overtaken),
            "deleted customers": sum(e[2] == "D" for e in ev), "re-created customers": sum(e[2] == "I" for e in ev)}
