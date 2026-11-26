# Our Export Broke Their Importer

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/csv-quote-writer/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/csv-quote-writer/demo.ipynb)

> The ticket export loaded with the right row count, and 88 customer notes came out different, because our writer escaped quotes with a backslash and their reader expected them doubled.

![csv quote writer](quoting.png)

## The short version

NOT a dialect sniffer (`csv-dialect-sniffer`, Day 142, guesses the dialect of a file you received). This is the
sending side: nine awkward note values written by 9 CSV writers, each file read back by 6 readers, compared cell
for cell. RFC 4180 says quote a field with a comma, quote or line break and double any quote inside it. It says
nothing about backslashes or about empty versus missing. Plus a fictional 2,000-row support-ticket export, seeded
`Generator(216)`. Every number is in `evidence.txt`.

| writer | values exact (of 9) in csv / pandas / polars / pyarrow / duckdb | 2,000-row export, any real reader |
|---|---|---|
| csv module, QUOTE_ALL, pandas `to_csv` | 8 / 8 / 8 / 8 / 8 | 2,000 rows, only blanks changed |
| polars `write_csv`, pyarrow `write_csv`, duckdb `COPY` | 8 / 8 / **9** / 8 / 8 | 2,000 rows; into polars all 2,000 intact |
| csv `doublequote=False, escapechar='\\'` | **5** across the board | **2,000 rows, 88 more notes changed, no error** |
| csv `QUOTE_NONE` + escapechar | 2 across the board | 4 readers refuse, csv module gets 2,066 rows |
| `",".join(fields)` | 4-5 | 3 readers refuse; csv module 2,066 rows; duckdb 2,066 rows, 0 intact |

## What it found

- **Every RFC-style writer round-trips commas, quotes, line breaks, CRLF and backslashes through every real
  reader.** The library is not the problem; a hand-rolled or MySQL-style dialect is.
- **Backslash escaping is the silent one.** No real reader understands `\"` by default. The file reads back as
  2,000 rows in all five, no error, and every quoted note (70) and every path ending in a backslash (18) comes back
  changed - 88 rows. Over 30 seeds the row count was right in 30 of 30 while 81-115 non-blank notes changed. A
  row-count reconciliation passes.
- **Empty and null collapse almost everywhere.** Only 3 of 54 writer-reader pairs keep them apart (polars, pyarrow
  or duckdb writing, polars reading). The csv module turns null into `""`; pandas, polars and duckdb readers turn
  `""` into null. 49-53 rows of the export change this way under every writer.
- **The naive join fails loudly or adds rows.** pandas, polars and pyarrow refuse the file; the csv module reads
  2,066 rows (48-75 extra per 2,000 over 30 seeds); duckdb's sniffer reads 2,066 rows with none intact.
- **A naive `split(",")` reader breaks even correct files** - 0 of 9 on QUOTE_ALL and pyarrow output.
- Negative: `pyarrow.csv.read_csv` with its default `newlines_in_values=False` still read every quoted line break
  correctly at this size; the documented risk did not show here.

## Business Impact
- **Before:** an export "works" because the row count matches; a partner finds the changed notes weeks later.
- **After:** one run shows which writer settings survive the consumer's reader, before the file ships.
- **Estimated ROI:** 2-4 hours per broken partner feed of back-and-forth and re-sends.

## Tech Stack
Python csv, pandas, polars, pyarrow, duckdb, numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type a value, see every writer's bytes and three readers' verdicts):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything: `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

## Learning Connection
Built alongside the CSV dialect work in `csv-dialect-sniffer` (Day 142) and the serialisation series (Days 213-215).
Applies: RFC 4180 quoting, writer/reader contract testing, empty-versus-null semantics.

## Impact Note
- **Who benefits:** data engineers shipping CSV exports to partners, analysts loading someone else's export.
- **Potential risks:** results are for the library versions pinned in `requirements.txt` with default reader
  settings; a consumer's reader configured with `escapechar='\\'` would read the backslash file correctly. Test
  with the consumer's actual reader and settings.
