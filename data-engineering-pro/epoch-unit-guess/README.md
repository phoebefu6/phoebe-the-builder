# The Timestamp Says 1970

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/epoch-unit-guess/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/epoch-unit-guess/demo.ipynb)

> An epoch timestamp is a bare integer with no unit on it, so every reader assumes one and every "guess the unit from the size" rule returns wrong dates around 1970, where dates of birth live, with no error.

![epoch unit guess](epoch_unit_guess.png)

## The short version

This build writes one instant as epoch seconds, ms, us and ns and passes each integer to 15 real readers with no
unit argument: Python `datetime.fromtimestamp`, pandas `to_datetime` and `read_json`, polars `from_epoch` and
`cast(pl.Datetime)`, `arrow.get`, Node `new Date`, SQLite `datetime()` bare, `'unixepoch'` and `'auto'`, DuckDB
`to_timestamp`, `epoch_ms` and `make_timestamp`, PostgreSQL 16 `to_timestamp` (embedded via `pgserver`) and MySQL
5.7 `FROM_UNIXTIME` (from a temp data directory). Then eight unit-guessing rules - five hand-rolled ones people
paste, and three that ship inside `arrow.get`, `pandas.read_json` and SQLite's `'auto'` modifier - are swept over
every day from 1900 to 2200 in each unit, to find the date ranges where each returns a different instant with no
error. Last, 3,000 fictional customers (`Generator(223)`) with sign-up times and dates of birth go through every
rule; 30 more seeds give the ranges. Every number is in `evidence.txt`.

| the integer (8 Dec 2026) | what came back |
|---|---|
| `1796688000` (seconds) | 1 January 1970 from pandas `to_datetime` and polars `cast`; 21 January 1970 from Node and DuckDB `epoch_ms`; right from 9 of 15 |
| `1796688000000` (ms) | year 58904 from DuckDB and PostgreSQL `to_timestamp`, no error; NULL from MySQL and SQLite; right from 4 of 15 |
| `1796688000000000` (us) | year 58904 from Node and DuckDB `epoch_ms`; 21 January 1970 from pandas `to_datetime` |
| `1796688000000000000` (ns) | right from pandas only (`to_datetime` and `read_json`); `arrow.get` refuses it as too large |

## What it found

- **The default unit belongs to the function, not to your data.** pandas `to_datetime` assumes ns, polars
  `from_epoch` assumes s, polars `cast(pl.Datetime)` assumes us, Node assumes ms. Written as seconds, 5 of 15
  readers return a date in January 1970. Too fine an assumption says 1970; too coarse says year 58904 or raises.
- **The pasted magnitude rule is wrong for six years of dates.** `< 1e11 is seconds, else ms` returns a wrong
  instant for every ms, us or ns date from 1966-11-01 to 1973-03-03 (2,314 days). The digit-count rule (`<= 10
  digits is seconds`) is wrong from 1969-09-08 to 1970-04-26 (230 days). Neither is ever wrong on a seconds column.
- **Library guessers have the same hole.** `arrow.get` reads ms dates from 1968-01-13 to 1971-01-12 as seconds
  (15 June 1970 comes back as the year 2421) and refuses every ms date before 1968. SQLite's `'auto'` reads the
  first 63 days of 1970 in seconds as Julian days, and reads ms values from 1963 to 1978 as seconds.
- **Dates of birth are where it bites.** 3,000 customers born 1940-2008, stored as ms: the magnitude rule returns
  253 wrong dates with no error (246-295 over 30 seeds), the digit-count rule 28 (19-42), `arrow.get` 124 wrong
  plus 1,214 refused. Sign-up times in 2024-2026 are read right by every rule that accepts the unit.
- **`pandas.read_json` leaves the column as integers, silently.** Any value below one year of seconds (31,536,000)
  switches date conversion off for the whole column: all 3,000 dates of birth stay integers. On a cohort born
  1970-1972 it did so in 29 of 30 seeds - the ones with at least one customer born on 1 January 1970 (value 0) -
  and read all 3,000 right in the other.
- **Rules that never refuse are the ones that return wrong dates.** A rule that only accepts dates landing in
  2000-2100 is wrong on just 37 days (ms values from 12 January to 17 February 1970 look like seconds in
  2000-2100), but refuses 2,588 of the 3,000 dates of birth.
- **One decision per column is better and still not safe.** Choosing the unit from the column median reads all
  3,000 dates of birth right in every seed, and gets 2,999 of 3,000 wrong on the cohort born 1970-1972.
- Negative: no rule returned a wrong instant for any 2024-2026 timestamp in any unit. The failure is confined to
  dates near 1970 and to readers called without a unit.

## Business Impact
- **Before:** a helper guesses the unit of a timestamp column; it works on event logs for years, then a
  date-of-birth or contract-start column passes through it and a few percent of customers silently get an age of
  1,400 years or a birth date in the 1970s that is off by decades.
- **After:** the unit travels with the column (`created_at_ms`, `timestamp[us]`), is passed explicitly to the
  reader, and the load checks the result lands in the expected range. The sweep shows exactly which dates your
  current rule gets wrong.
- **Estimated ROI:** one silent age or tenure error avoided in a customer table (typically a day or more of
  tracing once someone notices).

## Tech Stack
Python, pandas, polars, arrow, Node.js, SQLite, DuckDB, PostgreSQL 16 (pgserver, psycopg), MySQL 5.7 (PyMySQL),
matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type any epoch integer; the rules and in-process readers run live):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about 1 minute; starts and stops the servers): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=600 && python3 -m pytest -q`

## Learning Connection
Built while studying how each layer of the data stack reads raw values into types, alongside the parser series
(date-parser-ambiguity, int-overflow-cast, timezone-normalizer).
Applies: sweeping a heuristic over its whole input range to find where it fails, not just testing today's values.

## Impact Note
- **Who benefits:** data engineers joining feeds from Java or JavaScript systems (ms), Postgres or Parquet (us)
  and Unix tools (s); analysts loading JSON with pandas.
- **Potential risks:** versions matter (pandas' `read_json` inference and its ns default have changed across
  releases; MySQL 8 lifts the 2038 limit). The sweep is at midnight UTC per day; boundaries inside a day are not
  resolved. The customer data is fictional; how many of your dates sit near 1970 decides the size of the problem.
