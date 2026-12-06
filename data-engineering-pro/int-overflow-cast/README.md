# The Count Went Negative

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/int-overflow-cast/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/int-overflow-cast/demo.ipynb)

> A year of daily page views fit in an int32 column every day, and the annual total came back negative for 67 of 300 sites; the same value one past the limit is wrapped, clamped, nulled or refused depending only on which tool touched it.

![int overflow cast](int_overflow_cast.png)

## The short version

This build pushes 13 out-of-range integer operations through 16 real tools: Python's own int (the control), ctypes,
struct, numpy, pandas (numpy and nullable dtypes), pyarrow (default and `_checked` kernels), polars (strict and
`strict=False`), Node typed arrays, SQLite, DuckDB, PostgreSQL 16 (embedded via `pgserver`) and MySQL 5.7 (strict
and legacy `sql_mode=''`, from a temp data directory). Each answer is compared with the exact integer and classed
exact, wrap, saturate, null, float, invented, error or n/a. Then a fictional year of daily page views for 300 sites
(`Generator(221)`, int32 counts) goes through the annual total, the running total, and a load into an `INT` summary
column; 30 more seeds give the ranges. Every number is in `evidence.txt`.

| one value past the limit | wrong, no error | refused |
|---|---|---|
| store 2,147,483,648 in int32 | numpy, pandas, ctypes, Node wrap to -2,147,483,648; MySQL `sql_mode=''` clamps to 2,147,483,647; polars `strict=False` gives null | PostgreSQL, DuckDB, MySQL strict, pyarrow, polars, pandas nullable, struct |
| int32 max + 1 | numpy, pandas (both), pyarrow, polars wrap | PostgreSQL, DuckDB, pyarrow checked |
| sum of int32 past 2^31 | polars only (keeps Int32) | none |
| sum of int64 past 2^63 | numpy, pandas (both), pyarrow (both), polars wrap | SQLite |

## What it found

- **One value, four answers.** 2,147,483,648 into int32: wrapped by 4 tools, clamped by MySQL's legacy mode
  (with a warning only), nulled by polars `strict=False`, refused by 8. Python's int and SQLite (one 8-byte
  `INTEGER` type) keep it exact.
- **Careful on load, careless on arithmetic.** pyarrow and polars refuse an out-of-range cast, then wrap
  `int32 max + 1` with no error. pyarrow's `add_checked` and `cumulative_sum_checked` refuse; `pc.sum` has no checked
  version and wraps an int64 sum past 2^63 even in the checked setup.
- **polars keeps Int32 for sums.** In the page-view year, polars wraps the annual total for all 67 sites over
  2^31 and their running totals go negative (median first wrong day 274, in October). numpy, pandas, pyarrow,
  DuckDB, PostgreSQL and MySQL widen the total; pyarrow's `cumulative_sum` still wraps the running total.
- **A refused load is all-or-nothing.** Loading the correct totals into an `INT` column: PostgreSQL, DuckDB,
  MySQL strict, pyarrow, polars and pandas nullable refuse all 300 rows because of the 67. numpy, pandas, ctypes
  and Node wrap the 67, MySQL legacy clamps them, polars `strict=False` nulls them, struct refuses just those 67.
- **NaN becomes a number.** numpy's `astype(int64)` turns NaN into 0 with only a RuntimeWarning; pandas raises;
  pandas nullable, polars `strict=False` and SQLite give null.
- **Floats saturate here.** 3e9 into int32 saturates in numpy and pandas on this Apple Silicon (arm64) machine;
  x86 hardware converts differently and was not measured. Node wraps it to -1,294,967,296 (JavaScript's ToInt32).
- **MySQL strict is not strict about CAST.** It refuses -1 into `INT UNSIGNED`, but `SELECT CAST(-1 AS UNSIGNED)`
  returns 18,446,744,073,709,551,615 in the same session.
- Over 30 seeds, 29-65 sites pass the limit each year, and every silent tool is wrong on exactly those sites.
- Negative: no SQL engine got an int32 sum wrong; all widen the result type.

## Business Impact
- **Before:** a counter column typed `INT` years ago quietly passes 2.1 billion; a dashboard shows a negative
  total, or a summary load fails at 2 a.m. and blocks every row, and nobody can say which tool did what.
- **After:** run the probe against your own stack; count in int64 from the start; put a range check before every
  narrowing cast, because only some tools will refuse for you.
- **Estimated ROI:** one overflow incident avoided (typically a day of triage plus a restated report), and a load
  path that fails loud instead of shipping wrapped numbers.

## Tech Stack
Python, numpy, pandas, pyarrow, polars, Node.js, SQLite, DuckDB, PostgreSQL 16 (pgserver, psycopg), MySQL 5.7
(PyMySQL), matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type a value, pick a type and an operation; the in-process tools run live):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about 2 minutes; starts and stops the servers): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=600 && python3 -m pytest -q`

## Learning Connection
Built while studying type systems across the data stack, alongside the data-engineering serialisation series
(float-roundtrip, json-number-precision).
Applies: testing the real behaviour of each tool at the boundary, and catching silent wrong answers, not just errors.

## Impact Note
- **Who benefits:** data engineers choosing column types and load paths; analytics engineers moving work between
  pandas, polars and a warehouse; reviewers of schemas with `INT` counters.
- **Potential risks:** versions and hardware matter (polars, pyarrow and numpy behaviour has changed across
  releases; float-to-int conversion differs on x86). The page-view data is fictional; how many of your rows cross
  the limit decides the size of the problem.
