# The Dedupe Key Changed Between Runs

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/hash-stability/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/hash-stability/demo.ipynb)

> A pipeline hashes each row into a dedupe key so a row delivered twice is stored once, but the usual recipes give the same record a different key in a new process, a new column order or a second language, and every changed key is a duplicate row with no error.

![hash stability](hash_stability.png)

## The short version

This build takes ten ways to hash a row into a key: Python's built-in `hash()` (two forms), md5 of `str(row)`,
of a pipe-join and of three `json.dumps` variants, `pandas.util.hash_pandas_object`, polars `hash_rows`, and one
written byte spec (`typed canonical sha256`). Every key is computed in a fresh Python process started with a
fixed `PYTHONHASHSEED`, so the numbers reproduce. One record goes through six changes that leave it meaning the
same thing. Seven pairs of different records are checked for false merges. Then 3,000 fictional orders
(`Generator(224)`) are keyed on day 1 and the last 1,000 are delivered again on day 2 to a new process; each
re-delivered row with a new key would be inserted as a duplicate. Last, Python and Node 22 hash the same JSON
file with the same recipe. 30 more seeds give the ranges. Every number is in `evidence.txt`.

| what changed between the two runs | re-delivered rows, of 1,000, that got a new key |
|---|---|
| only the process | built-in `hash()` 1,000; md5 and pandas recipes 340; polars 605; canonical 0 |
| + columns arrive in another order | 1,000 for all but the two `sort_keys` recipes (340) and canonical (0) |
| + `qty` arrives as `3.0`, not `3` | 1,000 for every recipe except canonical (0) |
| + accents arrive decomposed (NFD) | built-in `hash()` 1,000; md5 and pandas 602; polars 758; canonical 0 |
| `PYTHONHASHSEED=0` pinned, nothing else | built-in `hash()` still 462; every other recipe 0 |

## What it found

- **`hash()` is salted per process.** One record gave 20 keys in 20 processes. As a stored key it duplicates
  all 1,000 re-delivered rows in every seed.
- **Pinning the seed did not rescue it here.** With `PYTHONHASHSEED=0` in both processes, 462 of 1,000 rows still
  got a new key: exactly the 462 rows with a null note (477-529 over 30 seeds, the null count every time). On
  this Python 3.11 build `hash(None)` comes from a memory address that moves between processes.
- **md5 of a printed form is stable until the row holds a set.** A set prints in hash order, so the same row gave
  6 keys in 20 processes, and an equal set filled in reverse order printed differently in 5 of 20 processes
  without leaving the process. `default=str` is what lets `json.dumps` print a set instead of refusing it. In
  the order feed this alone duplicates 340 of 1,000 rows (104-365 over 30 seeds).
- **`sort_keys=True` fixes one change of four.** It survives a new column order. `3` against `3.0` still changes
  every key, and that is what a single null does to an integer column read through pandas.
- **Frame hashers depend on column order and dtype.** pandas and polars both change every key when the columns
  move or `qty` becomes float. polars changed the key of every row with a tag in a new process (605; 569-642 over
  30 seeds) and none with the seed pinned, which matches hashing the set column with the built-in hash.
- **The recipes also merge different rows.** `hash(-1)` equals `hash(-2)` in CPython, so qty -1 and qty -2 share a
  key. The pipe-join merges `'a|b','c'` with `'a','b|c'`, `None` with the text `'None'`, and `1` with `'1'`.
  pandas gave `1` and `True` the same key. The JSON recipes kept all six pairs apart.
- **The same recipe in two languages is two recipes.** `json.dumps` and `JSON.stringify` agree on 0 of 3,000
  rows by default (spaces after separators, escaped non-ASCII). With compact separators and `ensure_ascii=False`
  they agree on 1,575; the other 1,425 are the rows with a whole-number amount, `12.0` in Python and `12` in
  JavaScript (1,514-1,664 agreed over 30 seeds). `1e16` prints as `1e+16` and `10000000000000000`.
- **The written spec held.** `typed canonical sha256` (sorted names, a type tag and length per value, NFC text,
  whole-number floats as integers, sets as sorted members, unknown types refused) gave 0 duplicates in every
  column and seed, and the JavaScript version of the same spec agreed on all 3,000 rows.

## What it did not find, and did not measure

- No recipe gave `0.1 + 0.2` and `0.3` the same key, and none collided on the 3,000 distinct orders.
- The canonical recipe treats 3 and 3.0, and NFC and NFD, as the same record. That is a decision, not a fact; a
  ledger that must tell them apart needs the opposite choice written down.
- Not measured: Linux, Python 3.12 or later (the `hash(None)` result is for 3.11.11 on macOS arm64), other polars
  or pandas versions, DuckDB or warehouse hash functions, integers above 2^53 in the JavaScript spec, nested sets.

## Business Impact
- **Before:** a re-delivered batch inserts hundreds of duplicate rows and nothing fails; someone finds it in a
  revenue total weeks later.
- **After:** a 10-recipe check on your own record shape before the key is chosen, and a byte spec that two
  services can both implement.
- **Estimated ROI:** one avoided duplicate-load incident, typically 1-2 days of backfill and reconciliation.

## Tech Stack
Python 3.11, worker subprocesses with fixed `PYTHONHASHSEED`, pandas, polars, Node 22 (optional), matplotlib,
Streamlit, pytest.

## Demo

**[Run the interactive demo notebook](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (paste a record, see which recipes keep its key):
```bash
pip install -r requirements.txt
streamlit run app.py
```

To rebuild every number:
```bash
python evidence.py && python make_chart.py && python build_notebook.py
python -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=1200
pytest -q
```

## Learning Connection
Built while studying idempotent loads and exactly-once delivery in data pipeline design.
Applies: choosing and specifying a deterministic row key, and testing it across processes and languages.

## Impact Note
- **Who benefits:** data engineers who own an incremental load, and the analysts downstream of its row counts.
- **Potential risks:** md5 and sha256 here are identity keys, not protection for personal data; the canonical
  spec merges 3 with 3.0 by design, which is wrong for a table where the type carries meaning. All data is
  fictional and seeded.
