# The Column Name Broke the Query

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/sql-identifier-quoting/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/sql-identifier-quoting/demo.ipynb)

> The same CREATE TABLE ran on five databases and stored three different column names; the reports that worked on SQLite failed on PostgreSQL, and 101 columns there came back with another column's value and no error.

![sql identifier quoting](sql_identifier_quoting.png)

## The short version

This build runs one DDL on five real, throwaway engines: PostgreSQL 16 (embedded via `pgserver`), MySQL 5.7 started
twice from a temp data directory (`lower_case_table_names=2`, the macOS default, and `=1`, the Windows default),
SQLite and DuckDB. It records what each engine stores, which spellings still find the column, which DDL is refused,
and what sqlglot's normaliser predicts. Then it builds a fictional 300-table warehouse (seeded `Generator(220)`,
1,889 columns in the styles real schemas mix) and references every column three ways. Each table holds one row
where column *i* is the value *i*, so a wrong answer is caught even when no error is raised. 30 more seeds give the
ranges. Every number is in `evidence.txt`.

| engine | tables refused (of 300) | unquoted reference: wrong, no error / refused | quoted exactly as declared: wrong / refused |
|---|---|---|---|
| PostgreSQL | 0 | **101** / 425 | 0 / **331** |
| MySQL (either setting) | 73 | 0 / 51 | 0 / 0 |
| SQLite | 73 | 0 / 32 | 0 / 0 |
| DuckDB | 73 | 0 / 51 | 0 / 0 |

Over 30 seeds: PostgreSQL returns another column's value for 83-119 unquoted references and refuses 298-361 quoted
ones; the other four refuse 66-94 tables and never return a wrong value.

## What it found

- **One DDL, three stored names.** `CREATE TABLE Orders (OrderID int)` stores `orderid` in PostgreSQL and `OrderID`
  in MySQL, SQLite and DuckDB. sqlglot's Snowflake model gives `ORDERID` (the SQL standard folds up).
- **Quoting means different things.** In PostgreSQL a quoted name is exact and case-sensitive: declared unquoted,
  `"OrderID"` fails; declared quoted, every unquoted spelling fails. In the other four, column names match
  case-insensitively whether quoted or not.
- **Two silent wrong answers, both in PostgreSQL.** `SELECT user FROM t` on a quoted `"user"` column returns the
  session user name (`'postgres'`). With columns `"id"` and `"ID"`, `SELECT ID` returns `"id"`. The other four
  engines refuse the twin table at CREATE.
- **No two engines share a reserved-word list.** `order` is refused everywhere, `user` only by PostgreSQL, `key`
  only by MySQL 5.7, `window` by PostgreSQL and DuckDB, `rank` by none of these versions.
- **The result header differs too.** For `SELECT orderid`, SQLite and DuckDB return the declared `OrderID`, MySQL
  echoes the query's spelling, PostgreSQL the folded name. In MySQL, lower-case queries give a header that is not
  the declared name for 521 of 1,284 columns, so a DataFrame keyed on the declared name raises `KeyError`.
- **sqlglot's model is right for matching, not for headers.** It agrees with PostgreSQL and MySQL; for SQLite and
  DuckDB it lower-cases quoted names too, while the engines return the declared case.
- **`lower_case_table_names` changes the stored table name** (`orders` under `=1`, `Orders` under `=2`) but not
  which queries work, on this case-insensitive Mac filesystem. Linux's default `=0` (case-sensitive table names) was
  not measured.
- Negative: names with spaces, quoted, worked in all five.

## Business Impact
- **Before:** a schema moves from SQLite tests or a MySQL app database into PostgreSQL; dashboards break on the
  quoted CamelCase columns an ORM created, and a few queries return the wrong column with no error.
- **After:** run the probe on your own DDL first; adopt one naming rule (lower-case snake_case, never quoted, never
  reserved) and every engine agrees.
- **Estimated ROI:** a migration's worth of "column does not exist" triage, typically 1-2 days, plus the incidents
  that the silent wrong answers would have caused.

## Tech Stack
Python, PostgreSQL 16 (pgserver, psycopg), MySQL 5.7 (PyMySQL), SQLite, DuckDB, sqlglot, numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type a CREATE TABLE and a SELECT; SQLite and DuckDB run live):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about 3 minutes; starts and stops the servers): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=600 && python3 -m pytest -q`

MySQL needs a `mysqld` binary (set `MYSQLD`); without one, and on platforms where `pgserver` will not start,
those engines are skipped and their tests are marked skip.

## Learning Connection
Built while studying SQL portability for warehouse migrations, alongside the data-engineering serialisation series.
Applies: testing a migration on the real target engine, with a check that catches wrong answers, not just errors.

## Impact Note
- **Who benefits:** data engineers migrating schemas between engines; analytics engineers writing SQL that runs on
  more than one warehouse; reviewers of ORM-generated DDL.
- **Potential risks:** versions matter (MySQL 8.0 reserves `rank` and `window`; Snowflake and BigQuery appear only as
  sqlglot models, not live engines). The column-style mix is fictional; your schema's share of quoted CamelCase
  decides how big the PostgreSQL problem is.
