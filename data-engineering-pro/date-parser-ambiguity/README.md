# Which Day Is 03/04/2026?

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/date-parser-ambiguity/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/date-parser-ambiguity/demo.ipynb)

> A UK export said 03/04/2026 and meant 3 April; the most common Python date parser read it as 4 March, put a third of the year's revenue in the wrong month, and raised no error.

![date parser ambiguity](date_parser_ambiguity.png)

## The short version

This build sends 16 date strings through 17 real readers: Python's `date.fromisoformat` (the control), dateutil
(default and `dayfirst=True`), pandas (default and `dayfirst=True`), polars, pyarrow, arrow, SQLite, DuckDB (`CAST`
and `read_csv` auto-detect), Node `new Date` read back in Singapore and New York, PostgreSQL 16 (embedded via
`pgserver`, `DateStyle` MDY and DMY) and MySQL 5.7 (strict and legacy `sql_mode=''`, from a temp data directory).
Each answer is classed against the readings a person could defend: as written, month first, day first, filled (a
partial date completed with invented fields), rolled (30 February moved to a real day), misread, null or error.
Then 2,000 fictional orders (`Generator(222)`) are written as UK, US and ISO files and loaded with each reader's
usual whole-column call; 30 more seeds give the ranges. Every number is in `evidence.txt`.

| the string | what came back |
|---|---|
| `03/04/2026` | 5 readers say 4 March, 5 say 3 April, 5 refuse, 2 return empty; none flags the ambiguity |
| `2026-03-04` (ISO) | 3 April from dateutil and pandas with `dayfirst=True`; 3 March from Node in New York |
| `March 2026` | 7 March from dateutil (today's day: run on 2026-12-07), 1 March from pandas and Node |
| `March 4` | 4 March 2001 from Node |
| `2026` | 7 December 2026 from dateutil, 31 December 2025 from Node in New York, a Julian day before year 1 from SQLite |
| `04/03/26` | 26 March 2004 from MySQL and DuckDB's CSV sniffer; 26 March of year 4 from DuckDB's cast |
| `2026-02-30` | 2 March from SQLite and Node in Singapore, 1 March from Node in New York |

## What it found

- **One string, two months, no warning.** `03/04/2026` splits the readers 5 month-first (dateutil, pandas, Node,
  PostgreSQL's default `MDY`) to 5 day-first (polars, DuckDB's CSV sniffer, PostgreSQL `DMY`, and the two
  `dayfirst=True` calls). The rest refuse it or return empty. No reader says "this could be either".
- **`dayfirst=True` is not "this file is day-first".** dateutil and pandas apply it to ISO strings too, so
  `2026-03-04` becomes 3 April. On a clean ISO file, `dateutil dayfirst=True` gets 723 of 2,000 orders wrong.
- **Partial dates are completed, not refused.** dateutil fills a missing day or year from today, so the same file
  parses differently tomorrow. Node fills a missing year with 2001. SQLite reads a bare `2026` as a Julian day number.
- **The per-value guessers are the dangerous ones on a real file.** The UK file through dateutil's default: 723 of
  2,000 orders on the wrong date and 35.4% of revenue booked to the wrong month (32.7%-39.1% over 30 seeds), no
  error. Node: the same 723 wrong plus 1,209 empty.
- **The format guessers depend on row one.** pandas guesses the format from the first value. The first row is
  ambiguous in 16 of 30 seeds, and pandas refuses the UK file in exactly those 16; the other 14 load perfectly.
  polars has no month-first slash pattern, so it refuses every US file and reads every UK file right.
- **Date-only ISO in JavaScript is UTC midnight.** Read back in New York, every one of 2,000 ISO dates is one day
  early (1.9%-4.0% of revenue crosses into the previous month).
- **Strict and legacy MySQL disagree on everything but ISO.** Strict refuses every non-ISO file; `sql_mode=''`
  loads all 2,000 rows as zero dates (empty) with no error.
- **`dayfirst=True` can refuse a clean ISO file.** pandas with `dayfirst=True` refuses the ISO file in 16 of 30
  seeds - the same 16 where the first row's day is 12 or less.
- Negative: on the main seed every reader got the ISO file right except `dateutil dayfirst=True` and Node in New
  York, and no reader accepted `31/04/2026`.

## Business Impact
- **Before:** a partner's export changes layout, or a pipeline moves from pandas to dateutil, and a third of a
  month's revenue quietly moves to another month; nobody sees it until a reconciliation weeks later.
- **After:** run the probe against your own stack; exchange dates only as ISO 8601; read with an explicit format;
  refuse any file whose rows do not all parse with that one format; never pass `dayfirst` as a file-level switch.
- **Estimated ROI:** one mis-booked month avoided (typically days of reconciliation and a restated report).

## Tech Stack
Python, python-dateutil, pandas, polars, pyarrow, arrow, Node.js, SQLite, DuckDB, PostgreSQL 16 (pgserver,
psycopg), MySQL 5.7 (PyMySQL), matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type any date string; the in-process readers run live):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything (about 2 minutes; starts and stops the servers): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb --ExecutePreprocessor.timeout=600 && python3 -m pytest -q`

## Learning Connection
Built while studying how each layer of the data stack reads text into types, alongside the parser series
(number-parser-locale, boolean-parser, duration-parser, timezone-normalizer).
Applies: testing each tool's real behaviour at the ambiguous boundary, and counting silent wrong answers, not just errors.

## Impact Note
- **Who benefits:** data engineers taking files from partners in other countries; analysts loading CSVs in pandas
  or polars; anyone moving a pipeline between tools.
- **Potential risks:** versions matter (pandas and polars inference has changed across releases); the readers
  that fill from today give different answers on a different day. The order data is fictional; how many of your
  days are 12 or less decides the size of the problem (about a third of a year's dates).
