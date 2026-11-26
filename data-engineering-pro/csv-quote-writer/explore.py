"""Our export broke their importer: one awkward value, 9 CSV writers, 6 CSV readers.

RFC 4180 says a field holding a comma, a double quote or a line break is wrapped in double quotes, and a quote
inside it is doubled. It says nothing about backslashes, empty-versus-missing, or whether a reader must accept a
line break inside quotes. So writers and readers that each look reasonable disagree, and the disagreement shows up
as the importer's row count, not as an error. This module writes a fixed set of awkward values with every writer,
reads every file with every reader, and records whether the rows came back exactly.

Every value is fictional. The export feed is seeded Generator(216).
"""

from __future__ import annotations

import csv
import io
import os
import tempfile
import warnings
from typing import Any, Callable, Dict, List, Optional

import numpy as np

warnings.filterwarnings("ignore")

Cell = Optional[str]
Rows = List[List[Cell]]
HEADER = ["id", "note", "city"]


# --- writers: rows (with None for a missing value) -> file text ----------------------------------------------
def _csv_writer(**kw: Any) -> Callable[[Rows], str]:
    def w(rows: Rows) -> str:
        buf = io.StringIO()
        wr = csv.writer(buf, **kw)
        wr.writerow(HEADER)
        wr.writerows([["" if c is None else c for c in r] for r in rows])
        return buf.getvalue()

    return w


def _frame(rows: Rows) -> Dict[str, List[Cell]]:
    return {h: [r[i] for r in rows] for i, h in enumerate(HEADER)}


def _pandas_w(rows: Rows) -> str:
    import pandas as pd

    return pd.DataFrame(_frame(rows), dtype=object).to_csv(index=False)


def _polars_w(rows: Rows) -> str:
    import polars as pl

    return pl.DataFrame(_frame(rows), schema={h: pl.Utf8 for h in HEADER}).write_csv()


def _pyarrow_w(rows: Rows) -> str:
    import pyarrow as pa
    import pyarrow.csv as pc

    sink = io.BytesIO()
    pc.write_csv(pa.table({h: pa.array(v, pa.string()) for h, v in _frame(rows).items()}), sink)
    return sink.getvalue().decode()


def _duck_w(rows: Rows) -> str:
    import duckdb

    con = duckdb.connect()
    con.execute("create table t (id varchar, note varchar, city varchar)")
    con.executemany("insert into t values (?, ?, ?)", rows)
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "x.csv")
        con.execute(f"copy t to '{f}' (header)")
        return open(f, newline="").read()


def _naive_w(rows: Rows) -> str:
    return "\n".join(",".join("" if c is None else c for c in r) for r in [HEADER] + rows) + "\n"


WRITERS: Dict[str, Callable[[Rows], str]] = {
    "csv module": _csv_writer(),
    "csv QUOTE_ALL": _csv_writer(quoting=csv.QUOTE_ALL),
    "csv backslash": _csv_writer(doublequote=False, escapechar="\\"),
    "csv QUOTE_NONE": _csv_writer(quoting=csv.QUOTE_NONE, escapechar="\\"),
    "pandas to_csv": _pandas_w,
    "polars write_csv": _polars_w,
    "pyarrow write_csv": _pyarrow_w,
    "duckdb COPY": _duck_w,
    "naive join": _naive_w,
}


# --- readers: file text -> rows (header dropped), None where the reader reports a missing value --------------
def _na(v: Any) -> Cell:
    return None if v is None or (isinstance(v, float) and v != v) else str(v)


def _csv_r(text: str) -> Rows:
    return [[c for c in r] for r in csv.reader(io.StringIO(text, newline=""))][1:]


def _pandas_r(text: str) -> Rows:
    import pandas as pd

    df = pd.read_csv(io.StringIO(text), dtype=str)
    return [[_na(v) for v in r] for r in df.itertuples(index=False)]


def _polars_r(text: str) -> Rows:
    import polars as pl

    return [list(r) for r in pl.read_csv(io.StringIO(text), infer_schema=False).iter_rows()]


def _pyarrow_r(text: str) -> Rows:
    import pyarrow as pa
    import pyarrow.csv as pc

    t = pc.read_csv(io.BytesIO(text.encode()),
                    convert_options=pc.ConvertOptions(column_types={h: pa.string() for h in HEADER}))
    return [[r[h] for h in t.column_names] for r in t.to_pylist()]


def _duck_r(text: str) -> Rows:
    import duckdb

    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "x.csv")
        open(f, "w", newline="").write(text)
        return [list(r) for r in duckdb.sql(f"select * from read_csv('{f}', all_varchar=true)").fetchall()]


def _naive_r(text: str) -> Rows:
    return [ln.split(",") for ln in text.splitlines()[1:]]


READERS: Dict[str, Callable[[str], Rows]] = {
    "csv module": _csv_r,
    "pandas read_csv": _pandas_r,
    "polars read_csv": _polars_r,
    "pyarrow read_csv": _pyarrow_r,
    "duckdb read_csv": _duck_r,
    "naive split": _naive_r,
}

# name -> the awkward note value. Row 1 carries it, row 2 is plain, so a reader that mis-parses row 1 shows it.
FIXTURES: Dict[str, Cell] = {
    "comma": "Smith, John",
    "quote": 'the "blue" one',
    "newline": "line one\nline two",
    "CRLF": "line one\r\nline two",
    "backslash-quote": '5\\" screen',
    "trailing backslash": "C:\\temp\\",
    "spaces": "  padded  ",
    "empty string": "",
    "missing (null)": None,
}


def rows_for(value: Cell) -> Rows:
    return [["1", value, "Paris"], ["2", "plain", "Lyon"]]


def roundtrip(writer: str, reader: str, rows: Rows) -> Rows:
    return READERS[reader](WRITERS[writer](rows))


def classify(writer: str, reader: str, fixture: str) -> str:
    """'ok', 'refuse', 'rows' (row count changed), or 'value' (right row count, a value changed)."""
    rows = rows_for(FIXTURES[fixture])
    try:
        got = roundtrip(writer, reader, rows)
    except Exception:  # noqa: BLE001 - a refusal is a result
        return "refuse"
    if len(got) != len(rows) or any(len(g) != 3 for g in got):
        return "rows"
    return "ok" if got == rows else "value"


def matrix() -> Dict[str, Dict[str, Dict[str, str]]]:
    return {w: {r: {f: classify(w, r, f) for f in FIXTURES} for r in READERS} for w in WRITERS}


# --- the export feed -----------------------------------------------------------------------------------------
def make_feed(seed: int = 216, n: int = 2000) -> Rows:
    """Support tickets with a free-text note. Most notes are plain; agents paste in commas, quotes, line breaks
    and Windows paths at realistic-ish rates; 5% of notes are blank and half of those are missing (null)."""
    rng = np.random.default_rng(seed)
    words = ["refund", "late", "box", "damaged", "call back", "resent", "address", "invoice", "VIP", "login"]
    rows: Rows = []
    for i in range(n):
        note: Cell = " ".join(rng.choice(words, size=int(rng.integers(2, 6))))
        u = rng.random()
        if u < 0.08:
            note = note.replace(" ", ", ", 1)
        elif u < 0.12:
            note = f'customer said "{note}"'
        elif u < 0.15:
            note = note + "\n" + str(rng.choice(words))
        elif u < 0.16:
            note = "see C:\\exports\\" + str(rng.choice(words)).replace(" ", "_") + "\\"
        elif u < 0.185:
            note = ""
        elif u < 0.21:
            note = None
        rows.append([str(10000 + i), note, str(rng.choice(["Paris", "Lyon", "Lille", "Nantes"]))])
    return rows


def feed_study(rows: Rows) -> Dict[str, Dict[str, Dict[str, Any]]]:
    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for w in WRITERS:
        out[w] = {}
        text = WRITERS[w](rows)
        for r in READERS:
            try:
                got = READERS[r](text)
            except Exception as e:  # noqa: BLE001
                out[w][r] = {"raised": type(e).__name__, "rows": 0, "intact": 0}
                continue
            intact = sum(a == b for a, b in zip(got, rows)) if len(got) == len(rows) else \
                sum(g in rows for g in got[: len(rows)] if isinstance(g, list))
            out[w][r] = {"raised": "", "rows": len(got), "intact": intact}
    return out


def check(value: str) -> List[Dict[str, str]]:
    """For the app: one note value, every writer's bytes, and what the csv module and pandas read back."""
    out = []
    for w, fn in WRITERS.items():
        rows = rows_for(value)
        text = fn(rows)
        line = text.split("\n", 1)[1] if "\n" in text else text
        res = {"writer": w, "bytes written (row 1 on)": repr(line[:60])}
        for r in ("csv module", "pandas read_csv", "pyarrow read_csv"):
            res[r] = classify_rows(rows, r, text)
        out.append(res)
    return out


def classify_rows(rows: Rows, reader: str, text: str) -> str:
    try:
        got = READERS[reader](text)
    except Exception:  # noqa: BLE001
        return "refused"
    if len(got) != len(rows):
        return f"{len(got)} rows"
    return "exact" if got == rows else f"read {got[0][1]!r}"
