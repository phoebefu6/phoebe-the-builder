# The Consumer Broke

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/schema-evolution-compat/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/schema-evolution-compat/demo.ipynb)

> The schema registry said the change was safe, the deploy went out, and the downstream job kept running and filled every row of the new column with nulls - no error anywhere, because whether a change is compatible depends on which reader opens the data.

![schema evolution compatibility grid](schema_evolution_compat.png)

## The short version

NOT a second registry (see built `schema-registry`, Day 98, which gives verdicts from rules) nor `schema-diff` (Day 2)
or `data-contract-validator` (Day 64): this build **tests the verdict against real readers**. Twelve ordinary changes
to a fictional order schema (1,000 orders per batch, seeded `Generator(228)`, seeds 1-30), each read in both directions:

- **backward:** a consumer already on the new schema reads data written with the old one;
- **forward:** a consumer still on the old schema reads data written with the new one.

Four real readers, nothing simulated: **Avro** (fastavro schema resolution), **Parquet** (pyarrow, dataset read with
the consumer's schema), **JSON** (a pydantic v2 consumer model) and **Protobuf** (proto3 wire format, dynamic
messages). Every row has an intended value - the writer's value in the reader's declared type, the reader's default
when the writer never had the field, or a refusal when the reader's contract cannot hold it - and every read is
**exact**, **refused** (correctly), **needless** (refused rows it could have read) or **silent** (no error, rows
wrong). The registry column is what Day 98's `registry.py` actually returns; a test re-runs it. Every number is in
`evidence.txt`.

| reader (24 reads = 12 changes x 2 directions) | exact | refused | needless | silent | silently wrong rows |
|---|---|---|---|---|---|
| Avro (fastavro) | 12 | 6 | 6 | **0** | 0 |
| Parquet (pyarrow) | 13 | 1 | 0 | **10** | 8,875 |
| JSON (pydantic) | 14 | 4 | 4 | 2 | 1,078 |
| Protobuf (proto3) | 14 | 0 | 0 | **10** | 8,015 |

## What it found

- **The registry was wrong for 7 of the 12 reads it called safe.** Over all 96 (change, direction, reader) reads it
  agrees 51 times, says safe where the reader returns wrong rows with no error 12 times, says safe where the reader
  refuses 8 times, and says break where the reader is exact 25 times.
- **Day 98 has add and remove the wrong way round.** It marks "add a required field" as forward-breaking and
  "remove a field" as backward-breaking. All four readers show the opposite: adding a required field breaks the NEW
  consumer reading old data (Avro and pydantic refuse, Parquet and Protobuf return 1,000 nulls or empty strings);
  removing one breaks the OLD consumer reading new data. Its prose says one thing and its flags the other.
- **The "safe" widenings are not safe everywhere.** float -> double changes the Protobuf wire type, so a new consumer
  reads all 1,000 old prices as 0.0 with no error; an old float consumer in Parquet silently rounds 969 of 1,000 new
  double prices, and Avro refuses them. int -> long is refused by an old Avro consumer although every value fits.
- **Making a field nullable is safe in one direction only.** The new consumer is fine; the old one gets 222 nulls
  (Parquet) or 222 empty strings (Protobuf) where its contract promised a value.
- **Avro is never silent; Parquet and Protobuf are silent 10 times each.** A missing Parquet column becomes null and a
  missing proto3 field becomes its zero value; neither format can say "I do not have this". Avro either resolves or
  refuses - and 6 of its refusals were rows it could have read (no reader-side alias, or long -> int with values that
  fit).
- **A rename is free in Protobuf and a column of nulls in Parquet.** The field number carries the meaning in proto;
  Parquet matches by name. An Avro alias only works on the reader side: the new consumer reads old data exactly, the
  old consumer still refuses new data.
- **pydantic coerces one way.** "3" -> int is accepted (old JSON consumer reads the new string exactly); 3 -> str is
  refused.
- **Structural, not statistical:** the outcome grid is identical in all 30 seeds. Only the number of wrong rows moves
  (narrow long -> int: 76-116 of 1,000 silently truncated in Protobuf and accepted out of contract by pydantic).
- Negative: reordering fields is exact everywhere; adding a field with a default is exact everywhere in the forward
  direction.

## Business Impact
- **Before:** a schema change is approved because a registry or a reviewer says "backward compatible", and the first
  sign it was not is a dashboard of nulls or zeros days later - with no failed job to trace it to.
- **After:** one run reads old data with the new consumer and new data with the old consumer, in the formats you
  actually ship, and compares rows, not exit codes, so the silent cells are seen before the deploy.
- **Estimated ROI:** one avoided silent-null incident (typically days of backfill and a restated report) per
  risky schema change; a registry rule set corrected where it had directions swapped.

## Tech Stack
Python, fastavro, pyarrow, pydantic v2, protobuf (dynamic proto3 messages), numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (pick the changes, change the seed):
```bash
pip install -r requirements.txt
PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python streamlit run app.py
```

Rebuild everything (about a minute): `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

## Learning Connection
Built while studying schema evolution rules (Avro schema resolution, Confluent compatibility modes, proto3 field
numbering) alongside the pipeline-correctness series.
Applies: testing a compatibility verdict against the readers that will actually open the data.

## Impact Note
- **Who benefits:** data engineers and platform teams running a schema registry or data contracts; anyone approving
  a producer change for Kafka, lakehouse or API consumers.
- **Potential risks:** the "intended value" is a definition: a JSON consumer accepting an id above 2^31 into a field
  declared 32-bit is counted as silent although Python holds the value, because the next typed sink will not. One
  library per format and one version each; other Parquet readers (Spark, DuckDB) and Protobuf runtimes may differ.
  Every value is fictional.
