<!-- phoebe header -->

[![Open the live site](https://img.shields.io/badge/%E2%96%B6%20open%20the%20live%20site-1f6feb?style=for-the-badge)](https://phoebefu6.github.io/phoebe-the-builder/)
[![Star this repo](https://img.shields.io/github/stars/phoebefu6/phoebe-the-builder?style=for-the-badge&label=star%20this%20repo&color=444444)](https://github.com/phoebefu6/phoebe-the-builder/stargazers)

### ▶︎ [Open the live site →](https://phoebefu6.github.io/phoebe-the-builder/)

Free and open. Every build links to its source.

<!-- /phoebe header -->

# phoebe-the-builder

Small, exact tools for the parts of data work that quietly go wrong.

Each one started with something breaking in a real pipeline: a metric that disagreed with itself, a parser that read the same bytes two ways, a model that looked fine until it shipped. Every tool ships with source, a runnable Colab/Binder notebook, a working app, a Dockerfile and CI.

**[Browse them by what you are trying to do →](https://phoebefu6.github.io/phoebe-the-builder/)**


---

## Move data in

*It lives somewhere else and it has to land here, on a schedule, without losing rows.*

| Tool | The problem it was built for |
|------|------------------------------|
| [API Pagination Extractor](data-engineering-pro/api-paginator/) | Paginated API pulls are hand-coded each time - one generic extractor speaks offset, page, cursor, and link-follow, with 429 retry/backoff built in. |
| [API to Warehouse Connector](data-infra-toolkit/api-warehouse-connector/) | Every Monday, someone on the team downloads CSVs from five different SaaS tools. This replaces that. |
| [Backfill Planner](data-engineering-pro/backfill-planner/) | Backfills are error-prone manual scripts - chunk the date range, persist every status, retry the flaky, quarantine the broken, and resume after a crash… |
| [CSV to PostgreSQL Loader](data-infra-toolkit/csv-loader/) | Loading data into our database is a manual nightmare - copy-paste into SQL, fight with column types, pray nothing breaks. |
| [CSV/JSON to Parquet Partitioner](data-engineering-pro/parquet-partitioner/) | Our data lake is a pile of CSVs - convert flat files into hive-partitioned, compressed parquet and prove the query speedup with a stopwatch. |
| [Incremental / CDC Loader](data-engineering-pro/incremental-loader/) | Full reloads take hours every night - load only what changed with watermark extraction, key upsert, and soft-delete tombstones. |
| [Streaming Window Aggregator](data-engineering-pro/streaming-aggregator/) | We can't compute rolling metrics live - event-time windows with watermarks in ~100 lines, with the same semantics Flink and Spark charge a cluster for. |
| [The Wildcard Matched Too Much - One Pattern Through 16 Matchers: macOS bash 3.2 Has No Globstar So **/*.csv Finds 319 of 1,021 CSVs, fnmatch and git ls-files Let * Cross / So data/*.csv Returns 293 for 92 Wanted, Recursive glob Skips 182 Dotfiles That pathlib Keeps, and gitignore Case Follows the Filesystem git init Ran On](data-engineering-pro/glob-semantics/) | The export job said data/.csv in bash and picked up 78 files; ported to Python with fnmatch it picked up 293, and the "every CSV" job written as /.csv… |


---

## Make raw values usable

*The bytes arrived. What they MEAN is a decision, and every layer decides differently.*

| Tool | The problem it was built for |
|------|------------------------------|
| [A Field Name Is an Identity, Not a String](automation-suite/header-casing/) | headers["X-Request-Id"] is the wrong shape, and not for style reasons. |
| [A File Has No Lines In It, a Splitter Makes Them](data-engineering-pro/line-ending-detector/) | A file has no lines in it. It has bytes. Lines are produced by a splitter, and every runtime ships a different one. |
| [A Numeric String Does Not Contain a Number, a Reader Assigns One](data-engineering-pro/number-parser-locale/) | A numeric string does not contain a number. It contains characters. |
| [A Percentage Column Is an Apportionment](analytics-engineering-bi/percent-recomputer/) | Round three equal rows to one decimal place and the column reads 99.9%. Every row is correct. |
| [A String Does Not Contain a Boolean, a Reader Assigns One](data-engineering-pro/boolean-parser/) | A string does not contain a boolean. A reader assigns one - and a reader is three separate decisions: an accept table… |
| [Allocate a Total Instead of Rounding Its Rows](data-engineering-pro/currency-rounder/) | A rounding function returns a number. It cannot return the fact that the rows no longer add up. |
| [Byte-Accurate Fixed-Width Parsing with a Pre-Flight Audit](data-engineering-pro/fixed-width-parser/) | Reading a fixed-width file is one line: pd.read_fwf(path, colspecs=...). |
| [CSV Cleaner](automation-suite/csv-cleaner/) | Turn a messy CSV export into a tidy, analysis-ready file - with an auditable report of every change. |
| [Dedup & Survivorship Pipeline](data-engineering-pro/dedup-pipeline/) | Duplicate records everywhere - normalize the variants, cluster by match keys, and merge each cluster into a golden record with field-level survivorship… |
| [Duplicate File Finder](automation-suite/duplicate-finder/) | Find byte-identical files hiding under different names - efficiently - and reclaim the space. |
| [Enumerate Every Viable Dialect Instead of Returning One](data-engineering-pro/csv-dialect-sniffer/) | csv.Sniffer().sniff() returns a Dialect or raises csv.Error. It has no third answer. |
| [First Name Came Out as Van - Six Splitters Against Twelve Naming Conventions, the Library Greets 9.15% Wrong and rsplit 38.50%, a Surname List Fixes Family-First Names by Breaking Western-Ordered Ones, and No Rule Over Word Positions Can Beat 41 of 51](data-quality-governance/name-splitter/) | The welcome email said "Dear van" because the import script split a full name on the first space, and no rule can fix it reliably: the string does not… |
| [JSON Flattener](data-engineering-pro/json-flattener/) | Every API response is nested. Every warehouse table is flat. |
| [Local-to-UTC Resolution with the Undecidable Cases Named](data-engineering-pro/timezone-normalizer/) | Normalising a local timestamp to UTC is one line: ts.replace(tzinfo=ZoneInfo(zone)).astimezone(utc). |
| [Lossless SQL Type Inference from Raw Text](data-engineering-pro/type-inferencer/) | Everything imported as string. Typing the columns is easy - typing them without silently corrupting data is the… |
| [ORDER BY Name Is a Collation, Not an Order](data-engineering-pro/sort-order-drift/) | ORDER BY name reads like a total order on a column. It is not. |
| [Render a GFM Table and Report What It Cannot Carry](automation-suite/markdown-tabler/) | Turning a DataFrame into a markdown table is one line. |
| [Report Every Reading a Conforming Parser Could Return](automation-suite/duration-parser/) | parse(text) -> timedelta cannot answer the question people actually have about a duration string, which is not "how long is this" but "does the parser… |
| [Report the Collisions a Sanitiser Creates](automation-suite/filename-sanitiser/) | sanitise(name) -> str is the wrong shape, and not because of which characters are on the deny-list. |
| [Report the Collisions a Slugifier Creates](automation-suite/slug-collider/) | slugify("Node.js at scale") and slugify("NodeJS at scale") both return nodejs-at-scale. Neither call is wrong. |
| [Same Customer, Three Rows - the Match Key Decides How Many Customers You Have: Six Keys Leave 44 to 19 Customers for 23 People, the Exact String Splits All 37 True Pairs and Still Merges the Two John Smiths, a Fuzzy Cluster Joins Anna Schmidt to Anna Müller at a Score of 53, and No Threshold Reaches Zero Errors](data-quality-governance/dedupe-key-choice/) | The same customer typed three ways is three rows, and the key a dedupe script matches on decides how many customers the table has: six keys leave… |
| [The Timestamp Says 1970 - One Instant in Four Epoch Units Through 15 Real Readers: Seconds Read as 1970 by 5, ms Read as Year 58904 by DuckDB and PostgreSQL With No Error, the Pasted Magnitude Rule Misreads Every ms Date From 1966-11-01 to 1973-03-03 So 253 of 3,000 Dates of Birth Come Back Wrong, arrow.get Returns the Year 2421 for June 1970, and pandas read_json Leaves the Whole Column as Integers When One Customer Was Born on 1 January 1970](data-engineering-pro/epoch-unit-guess/) | An epoch timestamp is a bare integer with no unit on it, so every reader assumes one and every "guess the unit from the size" rule returns wrong dates… |
| [Truncate to N Does Not Name an Operation](data-engineering-pro/unicode-width-truncator/) | "Truncate to 20" does not name an operation. A truncator is three decisions - a unit of length, a boundary rule, and… |
| [Two Formats, One Number, Two Customers - Digits-Only Splits 37 of 48 Duplicate Pairs, the Last-9-Digits Fix Merges 11 Pairs of Different People, the Library With the Country Field Gets 33/40 and Files a Spanish Mobile Under a French Customer, and 600 Seeded Strings Without a + All Had 3+ Valid Readings](data-quality-governance/phone-normaliser/) | The same customer typed their number two ways and became two customers, while a Spanish customer with a French address was filed under a French… |
| [Which Customer Record Is Real? - Five Survivorship Rules Agree on the Whole Record for 119 of 364 Customers, a Sync That Re-Stamps a Copied Address Makes Majority Keep the Stale One 20 Times of 20, a Per-Field Rule Gets 42% Fully Right Against a 55% Ceiling, and 45% of Customers Have a True Value No System Holds](data-quality-governance/golden-record/) | The same customer sits in CRM, billing and the web shop with three different addresses, and the golden record keeps whichever one your survivorship rule… |
| [Which Day Is 03/04/2026? - 16 Date Strings Through 17 Real Readers Split 5 Month-First to 5 Day-First With No Warning, dayfirst=True Turns ISO 2026-03-04 Into 3 April, Partial Dates Are Filled From Today (dateutil), From 2001 (Node) or Read as a Julian Day (SQLite), a UK File Through dateutil's Default Books 35.4% of Revenue to the Wrong Month, and pandas Refuses the Same File in Exactly the 16 of 30 Seeds Whose First Row Is Ambiguous](data-engineering-pro/date-parser-ambiguity/) | A UK export said 03/04/2026 and meant 3 April; the most common Python date parser read it as 4 March, put a third of the year's revenue in the wrong… |


---

## Prove it is right

*Something changed upstream. Find out before a dashboard does.*

| Tool | The problem it was built for |
|------|------------------------------|
| [Are These Two Tables the Same? - a Dump Hash Calls a Shuffled Copy Different 7 Times of 7, Count Plus Column Sums Lets Two Swapped Amounts Through Every Time, XOR Cannot See a Duplicate Pair, and the Typed Fingerprint That Gets 12 of 13 Right False-Alarms on One Amount Sitting on a Half Cent](data-quality-governance/table-checksum/) | The table was copied to another system and you can compare one number from each side: a hash of the dump calls a shuffled copy different every time, row… |
| [Column Anomaly Detector](data-quality-governance/anomaly-detector/) | Bad values slip into columns and nobody notices until a dashboard breaks - scan every column and get triaged, explainable alerts before they do damage. |
| [Data Contract Validator](data-engineering-pro/data-contract-validator/) | Producers break schemas without warning - put a YAML contract in CI so breaking changes block the merge and violating data never lands. |
| [Data Quality Scorecard](analytics-accelerator/data-quality-scorecard/) | Stop guessing how bad your data is - get a 0-100 score, a letter grade, and a ranked list of what to fix first. |
| [Dataset Snapshot Diff](data-quality-governance/data-diff/) | Between yesterday's snapshot and today's, what actually changed? |
| [dbt Test Generator](analytics-engineering-bi/dbt-test-gen/) | No tests on our models - this profiles a table and auto-generates a paste-ready dbt schema.yml. |
| [DQ Rules Engine](data-quality-governance/dq-rules-engine/) | Our data-quality rules live in a wiki nobody enforces - by the time a bad batch is caught, it's already in a report. |
| [Great Expectations Config Generator](data-infra-toolkit/gx-config-generator/) | Setting up data validation is tedious - so most teams skip it until something breaks in prod. |
| [History Was Overwritten - Seven SCD2 Builders All Pass the Clean Fixture, SQL <> Skips Every Change To or From NULL (473 Versions Lost, 19,498 of 240,000 Past Answers Wrong) While pandas != Writes a New Version Every Night (71,162 Extra Rows, No Wrong Answer), Nightly Snapshots Lose All 726 Same-Day Versions, Late Events Leave 35 Customers With the Wrong Current Row, and Only a Rebuild by Event Time Matches the 5,695 True Versions](data-engineering-pro/scd2-builder/) | We keep customer history so we can ask what tier someone was on in March, and the answer is wrong: seven ways to build that history all pass the clean… |
| [JSON Schema Validator](automation-suite/json-validator/) | A FastAPI microservice that validates JSON payloads against a schema and returns every error at once - so broken API contracts surface before they… |
| [Null Heatmap & Missingness Report](data-quality-governance/null-heatmap/) | df.isna().sum() answers the wrong question. |
| [Our Export Broke Their Importer - 9 CSV Writers x 6 Readers, Every RFC Writer Round-Trips Commas, Quotes and Line Breaks Through Every Real Reader, a Backslash-Escaped Export Loads as 2,000 Rows With 88 Notes Changed and No Error, Only 3 of 54 Pairs Keep Empty and Null Apart, and a Naive Join Is Refused by 3 Readers and Grows to 2,066 Rows in Two](data-engineering-pro/csv-quote-writer/) | The ticket export loaded with the right row count, and 88 customer notes came out different, because our writer escaped quotes with a backslash and… |
| [Revenue Went Up After the Join - the Declared unique(key, valid_from) Test Passed While the Join on the Key Added 14.5% Revenue, Upgraded Customers' Duplicates Moved Revenue 1.71x as Far as Rows, Two Defects That Cancel Fooled the Row Count (+6.5% Revenue) and the Revenue Total (Platinum -14.2%), and Only the Grain Check Caught All Six Broken Joins With No False Alarm](data-engineering-pro/fanout-join-audit/) | A lookup table had two rows for some keys, so the join counted those orders twice and the revenue report went up with no error anywhere - and the… |
| [Schema Diff Tool](data-infra-toolkit/schema-diff/) | Database migrations break things silently - catch schema changes before they hit production. |
| [Schema Registry](data-quality-governance/schema-registry/) | A producer changes a column type and three downstream jobs break silently - we find out from the dashboard, not before. |
| [Source-to-Target Reconciliation](data-quality-governance/reconciliation-checker/) | We copied a table from the source system into the warehouse and can't prove it matched - row counts drift and values silently differ. |
| [The Column Name Broke the Query - One DDL on Five Real Engines Stores Three Column Names, PostgreSQL Creates All 300 Tables and Returns Another Column's Value for 101 Unquoted References With No Error (SELECT user Gives the Session User), the Other Four Refuse the 73 Tables With a Case Twin, and Quoting Exactly as Declared Still Fails 331 Times in PostgreSQL](data-engineering-pro/sql-identifier-quoting/) | The same CREATE TABLE ran on five databases and stored three different column names; the reports that worked on SQLite failed on PostgreSQL, and 101… |
| [The Consumer Broke - Twelve Schema Changes Read Both Ways by Four Real Readers, the Registry Was Wrong for 7 of the 12 Reads It Called Safe and Has Add-Required and Remove-Field Swapped, Avro Is Never Silent While Parquet and Protobuf Return Wrong Rows With No Error 10 Times Each, float -> double Reads 1,000 Prices as 0.0 in Protobuf, and a Rename Is Free in Protobuf and a Column of Nulls in Parquet](data-engineering-pro/schema-evolution-compat/) | The schema registry said the change was safe, the deploy went out, and the downstream job kept running and filled every row of the new column with nulls… |
| [The Count Went Negative - 13 Out-of-Range Integer Operations Through 16 Real Tools: 2,147,483,648 Into int32 Is Wrapped by 4, Clamped by MySQL's Legacy Mode, Nulled by polars strict=False and Refused by 8, pyarrow and polars Refuse the Cast Then Wrap max + 1, polars Keeps Int32 for a Sum So 67 of 300 Sites' Yearly Page Views Come Back Negative, and One Overflowing Total Refuses All 300 Rows in PostgreSQL, DuckDB and MySQL Strict](data-engineering-pro/int-overflow-cast/) | A year of daily page views fit in an int32 column every day, and the annual total came back negative for 67 of 300 sites; the same value one past the… |
| [The Country List Changed - Today's Table Rebuilds 10 of 36 Published Months and Drops 6.3% of Revenue, a Code-Only History Join Reports 115.7%, the As-Of Join Still Rewrites 7 Months Because Three Moves Were Keyed In Late, and a Split Territory's History Cannot Be Restated: 50/50 Misplaces 10.2%, Post-Split Shares 20.5%](data-quality-governance/reference-data-versioning/) | Last year's revenue by region no longer matches the report that went out, because the territory list changed underneath it: joining to today's list… |
| [The Dedupe Key Changed Between Runs - Built-in hash() Gives 20 Keys in 20 Processes and Duplicates All 1,000 Re-Delivered Orders, Pinning PYTHONHASHSEED Still Re-Keys the 462 Rows With a Null, md5 of a Printed Row Breaks Once It Holds a Set (340 Duplicates), sort_keys Survives Column Order but Not 3 vs 3.0, json.dumps and JSON.stringify Agree on 0 of 3,000 Rows by Default, and a Typed Canonical Byte Spec Gives 0 Duplicates in Both Languages](data-engineering-pro/hash-stability/) | A pipeline hashes each row into a dedupe key so a row delivered twice is stored once, but the usual recipes give the same record a different key in a… |
| [The Filter Did Not Prune - One Hive-Partitioned Table (180 Files) Through DuckDB, DuckDB With dt as Text, pyarrow and pandas, Counted File by File: a Cast, strftime, Date Arithmetic and a Python UDF on dt All Still Prune, a Timestamp Filter Without dt Opens All 180 Files for Rows dt= Reads in 3 (26.2x the Bytes), Text-Typed dt Makes a Join Against a DATE Table Scan Everything (28.4x), and dt >= '2026-3-1' Returns 0 of 74,400 Rows With No Error Wherever dt Is Text](data-engineering-pro/partition-pruning/) | The query asked for one day of a partitioned table and read all of it - not because of a function around the date column, as the usual advice says, but… |
| [The ID Lost Its Last Digits - Only 3 of 9 JSON Readers Give 64-bit IDs Back in Every Column, One Null or One 123.0 Turns pandas, pyarrow and duckdb Columns to Double With No Error, pandas Reports int64 While 1,960 of 2,000 Snowflake IDs Are Wrong, and dtype='Int64' and dtype=str Do Not Fix It](data-engineering-pro/json-number-precision/) | A 64-bit customer ID went through a JSON reader and came back a few digits different, with no error, because one null in the same column turned the… |
| [The Late Events Never Landed - One Day of Courier Events Through Eight Watermark Strategies: a Global Watermark Drops a Stalled Region's Whole 25-Minute Dinner Backlog (705 Events), a Per-Partition Minimum Saves It but Holds Night Windows 4h46m on an Idle Partition, the Idleness Timeout Drops the Same 705 Again Because Idle and Stalled Look Identical, Underground Couriers Lose 39.1% of Their Revenue While Everyone Else Loses 1.25%, and Only 2 h Allowed Lateness With 1,814 Corrections Ends Exact](data-engineering-pro/watermark-lateness/) | One region's producer stalled for 25 minutes at the dinner peak; when it caught up, the live revenue dashboard threw away every one of those orders… |
| [The Number Changed After a Save - Seven of 15 Writers Keep Every Bit, a Typed-Amount Fixture Passes 14 of 15, %.15g and SQLite's Text Cast Change 65.9% of Computed Amounts While the Ledger Total Stays Identical to the Last Bit, and pandas Writes the CSV Exactly Then Its Default Reader Misses by up to 5,506 ULP](data-engineering-pro/float-roundtrip/) | A value was saved and loaded again and came back a few bits different, so the join on that column quietly stopped matching while the total still… |
| [The Override Did Not Apply - `<<: *defaults` Through 13 YAML Readers: 8 Merge, 4 Keep << as a Plain Key and Inherit Nothing With No Error (js-yaml 5, the yaml Package's Default, a YAML 1.2 Loader), Every Merger Is Shallow So All 108 Nested Overrides in a 300-Service Fleet Lose Their Siblings, and the yaml Package Refuses the File Once One Anchor Is Aliased 100 Times](data-engineering-pro/yaml-merge-key/) | The service config said <<: defaults and overrode one database host; the Python service got the new host and lost the port, and the Node service got no… |
| [The Path Escaped the Directory - os.path.join Drops the Base on an Absolute Name While Node path.join Keeps It, startswith(base) on the Join Lets 312 of 407 Hostile Names Out, normpath Still Passes the Sibling uploads-old, commonpath and werkzeug safe_join Miss All 69 Symlink Names, and a '..' Blacklist Refuses 123 Legit Files](data-engineering-pro/path-joiner/) | The upload service saved files at join(base, name) and checked the result started with the upload folder; a file called ../uploads-old/secret.txt passed… |
| [The Regions Do Not Sum to the Total - 'Regions Sum to Total' Passed for All Five Roll-Ups, a Recursive Walk Counted 8.2% of Dollars Twice and Placed 15.6% Nowhere, a 7.5% Plug Hid 23.8% Misplaced, and After Validation 13.4% Stays Unplaceable Because One Mis-Keyed Parent Cut an Area Off the Tree](data-quality-governance/hierarchy-reconciliation/) | The cost report by region does not tie to the ledger, or it ties and the regions are still wrong, because the org hierarchy it rolls up through has… |
| [The Replay Double-Counted - One CDC Log With Late Retries, an Ops Replay and 8 Consumer Crashes Through a Balances Mirror and an Amounts Ledger: the LSN Guard Still Leaves 129 Zombies Because a Delete Takes the Guard With It, the Same Guard on the Ledger Drops 122,662 of Late Money, Atomic Offsets Fix Crashes but Not the Replay, and Only Keeping All 20,000 Event Ids Is Exact](data-engineering-pro/cdc-replay/) | Ops re-sent one archived hour of change events to fix a downstream bug; the balances mirror quietly reopened 84 closed accounts, and the deposits… |
| [The Training Set Is Not the Population - a Quota on the Marginals Passed the One-Attribute Audit While Rural B Fell From 12% to 0.5% of the Training Set, Half of Its Good Payers Were Rejected While Overall Accuracy Moved 1.7 Points, and an Empty Cell Cannot Be Reweighted](data-quality-governance/sampling-bias-audit/) | Our training data matched the population on every attribute we checked. |
| [The Valid Address Was Rejected - Ten Validators Against the RFC, None Error-Free, the Tutorial Regex Refuses 1.18% of Sign-Ups (O'Brien, International), 9 of 10 Accept a Trailing Newline, and a 65-Octet Local Part Passes All Ten](data-quality-governance/email-validator/) | A customer called O'Brien cannot sign up because the form says their real address is invalid, while the same form accepts an address with a newline on… |
| [Which Value Wins? - {"a":1,"a":2} Through 14 JSON Readers: Last Wins in 7, First in 3, 4 Refuse and 61 of 91 Reader Pairs Disagree, polars and duckdb Lose All 46 Concatenated Refund Patches With No Error, ignore_errors Turns duckdb's Refusal Into First-Wins, and a Regex Pre-Flight Misses Every Escaped Key](data-engineering-pro/duplicate-json-keys/) | The same order said "paid" in one system and "refunded" in another, because the JSON line named its status twice and the two readers kept different ones. |


---

## Control who sees what

*Who owns this column, who may read it, and can you show an auditor?*

| Tool | The problem it was built for |
|------|------------------------------|
| [Business Glossary Manager](data-quality-governance/business-glossary/) | "Active user" means five different things to five teams, so every metric argument starts from zero - this gives each business term one owned, versioned… |
| [Column-Level Lineage Parser](data-engineering-pro/column-lineage/) | Table-level lineage tells you model B reads model A. |
| [Compliance Checker](document-intelligence/compliance-checker/) | Run a document against a policy ruleset before the auditor does. |
| [Consent & Purpose Tracker](data-quality-governance/consent-tracker/) | We process personal data for purposes the user never agreed to - and can't prove otherwise when asked. |
| [Data Access Auditor](data-quality-governance/access-auditor/) | "Who can see the PII table?" takes a week of digging, so over-privileged and stale access piles up unnoticed - ingest your access grants and get… |
| [Data Dictionary Generator](document-intelligence/data-dict-gen/) | Point it at a table, get a documented data dictionary - types, PII flags, descriptions. |
| [Data Lineage Visualizer](data-infra-toolkit/data-lineage-viz/) | Paste SQL, see what breaks when you change a table. |
| [Data Retention Enforcer](data-quality-governance/retention-enforcer/) | We keep everything forever - storage bloats and we are one audit away from a finding for holding personal data past its purpose. |
| [ERD Generator from SQL](data-infra-toolkit/erd-generator/) | "We don't have database diagrams" - paste your CREATE TABLE statements and get an instant ER diagram. |
| [Lightweight Data Catalog](data-quality-governance/data-catalog/) | Nobody knows what tables and columns exist, what they mean, or who owns them - so every analysis starts by pinging three people on Slack. |
| [Model Card Generator](ml-engineering-toolkit/model-card-gen/) | "No model documentation." - a model with no card is a black box: nobody knows what it's for, what it trained on, or where it breaks. |
| [PII Detector and Masker](data-infra-toolkit/pii-detector/) | "We accidentally share sensitive data in staging" - scan CSV data for PII and mask it before it leaves production. |
| [Policy-Driven PII Redactor](data-quality-governance/pii-redactor/) | "We masked the PII, so the extract is safe to share." Two things are usually wrong with that. |
| [Privacy Policy Generator](mini-saas-products/privacy-policy-gen/) | Legal templates cost money and are still generic - answer a short questionnaire and get a GDPR/CCPA-aware policy draft plus a checklist of the… |
| [Subject Access Request Extractor](data-quality-governance/dsar-extractor/) | A subject access request arrives with one email address. Finding the rows is easy. |
| [The Anonymised Export Was Re-identified - Postcode + Date of Birth Make 2,932 of 3,000 Exported Residents Unique in a Town of 60,000, 6 of 40 Generalisations Reach k = 5 Without Suppression and All Drop the Birth Date or Cut the Postcode to Its Sector, 'Unique in the Export' Overstates 'Unique in the Town' 1,200-fold at a Coarse Key and Not at All at a Fine One, and a Register Missing 20% of the Town Names the Wrong Person 101 Times](data-quality-governance/k-anonymity-check/) | The names were removed and the export still points at one person: in a town of 60,000, postcode plus date of birth make 2,932 of 3,000 exported… |
| [We Removed the Attribute and It Still Discriminates - Two Features That Each Look Like Noise Predict the Group at 0.92 Together, Drop-One Importance Hides the Obvious Proxy, and the Fix That Reaches Parity Lowers Accuracy Against History While Raising It Against True Skill](data-quality-governance/proxy-variable-finder/) | We took group out of the model. It still selects that group at well under half the rate of everyone else, two of the… |


---

## Know when it breaks

*The pipeline fails at 3am. The question is whether anyone finds out before the meeting.*

| Tool | The problem it was built for |
|------|------------------------------|
| [Cron Job Monitor](automation-suite/cron-monitor/) | A dead-man's-switch for scheduled jobs - heartbeat in, email out when a job goes silent. |
| [Data Freshness Monitor](data-infra-toolkit/data-freshness-monitor/) | Dashboards show stale data and nobody notices - this tool catches it first. |
| [Data Pipeline Monitor Agent](ai-agent-workshop/pipeline-monitor-agent/) | "We discover pipeline failures from angry users" - an agent that catches failures, slow runs, row-count drops, and silent staleness before anyone… |
| [Database Health Dashboard](data-infra-toolkit/db-health-dashboard/) | One screen of database visibility - cache hits, latency, locks, replication lag - scored red/amber/green so problems surface before users notice. |
| [Environment Variable Checker](automation-suite/env-checker/) | A pre-flight check for environment variables - declare what your app needs, validate it before you ship, and fail the deploy if anything's missing or… |
| [Incident Response Agent](ai-agent-workshop/incident-agent/) | Incident playbooks exist but nobody follows them - this agent executes the runbook step-by-step and escalates when a remediation step fails. |
| [It Answered From Last Quarter's Document - the Index Read 89% Fresh While 27% of Answers Quoted a Changed Fact, and the Dashboard Ranked a Dearer, Worse Reindex Schedule Above a Cheaper, Better One](llmops-genai-platform/rag-staleness/) | The dashboard said the index was 89% fresh, and 27% of the answers it served quoted a fact the source had already changed. |
| [It Is Slow and Nobody Knows Where - Per-Hop p99s Summed to 792 ms Over an SLO the Chain Missed by 51, the LLM Owned 83% of the Mean and the Reranker 52% of the Tail, and Three Config Fixes Beat a Smaller Model on p99 While Saving 6x Less Mean](llmops-genai-platform/latency-budget/) | Every hop of the RAG chain has its own latency dashboard, and adding them up said we were 792 ms over the SLO. |
| [It Started Refusing Valid Requests - the Dashboard Read the Upgrade as a Two-Thirds Cut in Refusals While True Refusals Rose 39% and Over-Refusal Doubled, and a Campaign Week Doubled the Rate With Both Errors Unchanged](llmops-genai-platform/refusal-rate-monitor/) | The dashboard said the upgrade cut refusals by two thirds. |
| [Log Parser and Alerter](automation-suite/log-parser/) | Stop grepping logs by hand. Parse mixed-format logs into structured records, see the severity breakdown and top… |
| [Metric Anomaly Alerter](analytics-engineering-bi/metric-alerting/) | We notice metric drops late - this watches a metric and fires the day it moves, with three independent detectors. |
| [Model Drift Detector](ai-agent-workshop/model-drift-detector/) | Models degrade silently in production - this watches a live window against the training reference via PSI and alerts before accuracy quietly rots. |
| [Pipeline SLA Monitor](data-engineering-pro/pipeline-sla-monitor/) | A pipeline that lands late, runs slow, goes stale, or arrives thin usually breaks a consumer before anyone on the data team notices. |


---

## Find out what is in it

*A new dataset landed. Two hours of profiling before you can say anything about it.*

| Tool | The problem it was built for |
|------|------------------------------|
| [Auto-EDA Dashboard](analytics-accelerator/auto-eda/) | Drop in a CSV, get the whole first-look in seconds - shape, missingness, dtypes, distributions, correlations, and the quality problems worth a human's… |
| [Correlation & Multicollinearity Explorer](data-science-cookbook/correlation-explorer/) | "Which features relate?" - a correlation heatmap plus VIF to catch the redundant, collinear features that quietly wreck a model. |
| [Customer Segmentation Tool](analytics-accelerator/customer-segments/) | Find your natural customer groups with KMeans - auto-picks the number of segments, names each one, and shows how distinct they really are. |
| [Outlier Explainer](data-science-cookbook/outlier-explainer/) | "Which rows are weird, and why?" - Isolation Forest finds the anomalies; per-feature z-scores explain each one. |
| [PCA/UMAP Explorer](data-science-cookbook/dim-reducer/) | "Too many features to see" - project high-dimensional data down to 2D and actually look at its structure. |
| [Survey Results Analyzer](analytics-accelerator/survey-analyzer/) | Turn a raw survey export into a type-aware summary in seconds - NPS, Likert scores, choice breakdowns, and open-text sentiment. |
| [Topic Modeling Tool](data-science-cookbook/topic-modeler/) | "What are these documents about?" - discover the themes in a text pile automatically, no labels required. |
| [User Feedback Analyzer](mini-saas-products/feedback-analyzer/) | We have 10K reviews and no insights - this turns raw feedback into a sentiment split, ranked complaints, ranked praises, and the one thing to fix first. |


---

## Turn it into a number people act on

*One metric, three dashboards, three answers. Define it once and serve it.*

| Tool | The problem it was built for |
|------|------------------------------|
| [Close Enough to Be Wrong - Two Real Readers of an Approximate Distinct Count Against the Exact Count of the Same Rows: DuckDB Spreads 12.49% (Like a 64-Register Sketch) and polars 0.58%, a True +1% Week Shows as a Fall at 45.7% of Sites, the True Top Campaign of 20 Is Named in 43.0% of Months, a 1,000-Member Rule Makes 24.1% Wrong Calls, a True 5.00% Conversion Prints 2.78% to 7.88%, and the Same 100,000 Customers Count as 96,025 or 106,510 Depending on the Column Type](analytics-engineering-bi/distinct-count-approx/) | Unique visitors rose 1% at every site, and the dashboard showed a fall at nearly half of them, because the fast distinct count it used is off by 13% and… |
| [Cohen's d Is Not the Effect. It Is One Summary of It, and the Summaries Disagree](data-science-cookbook/effect-size-reader/) | "d = 0.5, a medium effect" is read as a fact about how big something is - so this holds d exactly fixed, changes nothing but the shape of the… |
| [Cohort Analysis Tool](analytics-accelerator/cohort-analysis/) | "Retention analysis takes our analyst 2 days" - turn a raw event log into a cohort retention heatmap in seconds. |
| [Dashboard Spec Generator](analytics-engineering-bi/dashboard-spec/) | Dashboards built from vague asks - this reads the data's shape and recommends the right charts, with the reasoning. |
| [Funnel Analyzer](analytics-accelerator/funnel-analyzer/) | See exactly where users drop off - biggest leak called out, step-by-step conversion, and a segment comparison. |
| [Growth Is Infinite - Six Conventions and Seven Real Readers of Percent Change From a Zero or Negative Base: the Usual Formula Points the Wrong Way on 56 of 56 Loss-Making Lines, COALESCE to 0 Leaves Only 207 of 300 Lines Right, the Average Growth of One Table Is +inf, NaN, +937.3%, +931.9% or +793.6% While the Total Grew +18.0%, 18 Lines Holding 0.031% of Profit Own That Average, polars and DuckDB Pass 9 Dormant Lines Through "Grew Over 20%" Because NaN Sorts High, and SQLite INTEGER Columns Print +0.0% for 40 to 50](analytics-engineering-bi/growth-from-zero/) | A product line cut its loss in half and the report printed -50%. |
| [Inline SVG Trend Marks That Report Their Own Scale](analytics-engineering-bi/sparkline-gen/) | Adding a sparkline column to a table is one line of pandas. |
| [Is This Growth, or Is It December? - Four Seasonal Adjustments Scored at 4,800 Month-End Closes on 100 Fictional Shops Whose Underlying Level Is Known: Plain STL Gets the Month's Direction Right in 59.9% While Always Saying "Up" Gets 61.8% and the True Pattern Only 64.8%, a Weekday Correction Then Three Months Against Three Reaches 70.1%, STL Reverses 28.1% of Its First-Printed Directions Within 24 Months, a Real 20% December Campaign Shows 47.9% at the First Close and 6.3% a Year Later, and One Bad April Adds a False +23.72% to the Next](analytics-engineering-bi/seasonality-adjust/) | Sales are up on last month, but it is December and they always are. |
| [KPI Tracker](analytics-accelerator/kpi-tracker/) | Execs ask for the same metrics every Monday - this turns a metric time series into the answer automatically. |
| [KPI Tree / Driver Decomposition](analytics-engineering-bi/kpi-tree/) | "Why did revenue move?" - this splits a KPI's change across its drivers exactly, with no residual. |
| [Last Month's Number Changed - One Fictional Shop (262,992 Orders, 21 Months) Stamped With Event Date and Arrival Date, Every Way of Producing the Month's Number Run in DuckDB: a Month-End Snapshot Is 2.23% Short With a Tenth of Orders on a Three-Day Feed (10.37% With All of Them), Month-to-Date Against Last Month Recomputed Today Reads 18.32 pp Too Low on Day 3 and Points the Wrong Way in 10 of 21 Months, the Latest Week Shows a Fall on 625 of 638 Evenings, a High-Water-Mark Loader Without a Lookback Never Loads 31.11% of Revenue, and One Late Store File Leaves June 3.92% Short at a + 3 Day Close](analytics-engineering-bi/late-arriving-facts/) | The month closed, the number went to the board, and a week later the dashboard showed a different one, because orders keep reaching the warehouse after… |
| [Metric Catalog & Ownership](analytics-engineering-bi/metric-catalog/) | Which metrics exist, and who owns them? A registry with tiers, dependencies, and automated governance that flags the… |
| [Metrics Layer / Semantic Definitions](analytics-engineering-bi/metrics-layer/) | Every dashboard computes revenue differently - a metrics layer makes one governed definition the single source of truth. |
| [Natural Language to SQL](analytics-engineering-bi/nl-to-sql/) | Non-analysts can't query the warehouse - NL→SQL lets them ask in English, behind guardrails that keep it read-only and in-schema. |
| [Period-over-Period Metric Diff](analytics-engineering-bi/metric-diff/) | "Conversion is up 5% this week!" - but is it a real shift or just noise? |
| [Pivot Narrator](analytics-engineering-bi/pivot-narrator/) | Nobody reads the pivot table. |
| [Revenue Moved After the Close - One Fictional Ledger (9,600 Invoices, 24 Months, Exactly Flat in Local Currency) Converted to USD by Every Common Rate Convention on Simulated Rates: the Month-End Rate Is 0.63% From Invoice-Date Conversion in a Typical Month and 1.71% in the Widest While the 24-Month Totals Agree to -0.01%, a Flat Business Shows Months From -2.25% to +1.48%, a Dashboard Converting History at Today's Rate Moves a Closed Month by 1% or More Within 30 Days in 10 of 24 Months, 90% Month-End Billing Takes the Monthly Average From 0.04% to 0.52% Away, and a Two-Decimal Rate Column Overstates the Small-Quote Currency by 62%](analytics-engineering-bi/fx-conversion-timing/) | Finance and the dashboard report different revenue for the same month from the same invoices, because each one converted foreign currency at a different… |
| [Sales Forecast Dashboard](analytics-accelerator/sales-forecast/) | Get sales forecasts out of someone's spreadsheet - a reproducible forecast with a confidence band and an honest accuracy check. |
| [Scheduled Report Sender](analytics-engineering-bi/report-scheduler/) | Weekly reports sent by hand - this defines a report once on a cron and previews every scheduled send (a dry run that never emails). |
| [Self-Serve Data Explorer](analytics-engineering-bi/self-serve-explorer/) | Analysts get pinged for every number - a self-serve explorer lets anyone pivot, aggregate, and filter without SQL or a ticket. |
| [SQL Optimizer Advisor](analytics-engineering-bi/query-optimizer/) | Slow queries, no idea why? This lints SQL for the anti-patterns that quietly force full table scans. |
| [The Dashboard Total Does Not Match the Rows - Eleven Real Readers of "Overall Conversion" on a Fictional 40-Store Chain: SUM/SUM Is 12.34% While AVG(rate) and the pandas pivot_table 'All' Row Say 17.36%, SQLite Integer Division Returns 0.00% and np.average With the Correct Weights Returns nan, the Gap Is Exactly -cov(visits, rate)/mean(visits), It Vanishes When Size and Rate Are Unrelated (+0.02 pp), and on the Real Berkeley 1973 Table the Choice of Total Row Flips Women From 14.2 pp Behind to 4.3 pp Ahead](analytics-engineering-bi/average-of-averages/) | Every store's conversion rate on the dashboard was right, and the total underneath them was wrong by five points, because it averaged the rates. |
| [The Month Totals Moved Overnight - Fifteen Real Readers of "the Week" Over 1,461 Days: Friday 1 January 2027 Gets Six Names and Three Readers Call It 2027-W53, year(d), week(d) Merges 9 Days 366 Days Apart, Sunday Is Day 0, 6 or 7, a Flat Fictional Shop Shows -35% Then -65% at New Year in %U Weeks and Grows +1.92% in the 53-Week Year, Month Totals From a Weekly Table Miss by -17.65% to +21.19%, and Moving the Week Start From Monday to Sunday Moves 16 of 48 Months by 20% or 25%](analytics-engineering-bi/date-bucketing/) | Someone changed the week start from Monday to Sunday, and a third of the month totals moved by 20% or more, in a shop whose sales never changed. |
| [The Top 10 Has 12 Rows - Eight Real Readers of "Top 10" on a Fictional 200-Rep Board With Ties at the Cut: RANK Returns 12.78 Rows on Average (Max 21) and DENSE_RANK 99.14, Every LIMIT-Style Reader Returns Exactly 10 and Pays a Different List After a Reload in 83.0% of Months, DuckDB LIMIT, SQLite LIMIT, nlargest and head Agree on One File in 18.0% of Months, DuckDB on 8 Threads Gives 17 Different Top-100s in 30 Identical Runs, and LIMIT/OFFSET Paging Repeats 762 Rows Even on One Thread While a Unique Tiebreak Gives 0](analytics-engineering-bi/top-n-with-ties/) | The bonus went to "the top 10", and which 10 got it was decided by the order the rows happened to be loaded in. |
| [Two Tools, Two Medians - Ten Real Readers of the Same Twelve Fictional Tickets: the Median Is 24, 31 or 38 Hours and the p95 Runs From 60.00 (polars) to 107.25 (Python statistics.quantiles, Above the Longest Ticket), polars median() and quantile(0.5) Disagree With Each Other, a 90-Hour p95 Target Passes 142 of 200 Teams in pandas and 78 in OFFSET SQL While 103 Truly Meet It, and NumPy 1.26.4 Breaks Type 3 Ties the Wrong Way](analytics-engineering-bi/median-definition/) | Two tools were asked for the 95th percentile of the same twelve tickets; one said 60 hours, the other said 107, and neither one had a bug. |
| [Which Driver Moved It? - One Change in visits x conversion x order value Split by Every Common Bridge on Fictional Data: the One-at-a-Time Bridge Leaves a Median 6.28% of the Change With No Owner When Drivers Move 10% Each (a Tenth or More in 34.5% of Cases), the Six Waterfall Orders Name Different Largest Bars in 9.3% of Cases at 10% and 30.4% at 40%, Shapley and LMDI Disagree on the Largest Bar in 0.00%, the Yearly Bridge Is 9.4% to 12.1% Away From the Sum of 12 Monthly Bridges, and LMDI Has No Answer on 72 of 300 Product Lines With New Launches or Negative Margins](analytics-engineering-bi/metric-decomposition/) | Revenue moved, three drivers moved with it, and the bridge slide names a different main driver depending on which bar the analyst put first, or leaves… |
| [Which Pipeline Is Expensive? - Six Unit-Cost Metrics Scored Against the Money Each Pipeline's Fix Saves: Cost per Row Loaded (Rank Agreement 0.10) Calls the Full Rebuild the Cheapest of Eight While It Costs 4.8x Its Incremental Twin, a 300-Row fx Job Is the Dearest Pipeline Because 94% of Its Bill Is Warehouse Minimum and Idle Tail, a Shared Warehouse Flips the Leader, and 79% of the Modelled Bill Is Avoidable](data-engineering-pro/pipeline-cost-per-row/) | The cost dashboard ranked the pipelines by cost per row, and the one that was wasting the most money came out as the cheapest of eight. |


---

## Decide what is actually true

*The line went up. Whether that means anything is a separate question.*

| Tool | The problem it was built for |
|------|------------------------------|
| [A Measured Lift Is a Lift at an Age](data-science-cookbook/novelty-decay/) | The test said +10%, the launch delivered +2%, and the chart everyone blames it on cannot tell you whether the effect faded or whether you measured… |
| [A Normality Test Is a Power Curve, Not a Gate](data-science-cookbook/normality-test-trap/) | Shapiro-Wilk says your data is not normal, so you abandon the t-test. |
| [A p-value Is a Random Variable, and the Spread of That Variable Is the Result](data-science-cookbook/p-value-dance/) | "p = 0.049" gets written up as a finding, but nobody has ever watched the same study run twice - so this replays one true effect forty thousand times… |
| [A Segment You Found Is Not a Segment You Named](data-science-cookbook/heterogeneous-effects/) | The test won overall, then somebody sliced it by country, device, plan and tenure and found the segment it hurt - and on a launch that helped every… |
| [A Split Is a Hypothesis, and Passing Its Test Is Not Evidence](data-science-cookbook/srm-detector/) | The experiment dashboard says the split came out 49.3 / 50.7. |
| [A Split Test Measures a Transfer Between the Arms](data-science-cookbook/interference-check/) | The A/B test said +26%. It shipped to everybody and nothing moved. |
| [A Stopping Rule Is Part of the Test](data-science-cookbook/peeking-cost/) | Somebody opens the experiment dashboard every morning and ships the variant the day it goes green. |
| [A/B Test Calculator](analytics-accelerator/ab-test-calc/) | Stop eyeballing significance. Enter your A/B numbers, get a proper two-proportion z-test - p-value, confidence… |
| [AIC Ranking Plus an Absolute Goodness-of-Fit Test](data-science-cookbook/distribution-fitter/) | Fitting ten distributions and ranking them by AIC is four lines of scipy. |
| [ANOVA Says Something Differs, and the Five Ways to Ask Which Pair Name Different Pairs](data-science-cookbook/anova-posthoc/) | The ANOVA came back significant and now someone has to say which groups differ - and the five usual ways of finding out name different pairs on the same… |
| [Before-and-After Data Is Not Two Groups, and Analysing It as Two Throws the Correlation Away](data-science-cookbook/paired-power/) | We measured the same stores before and after, then tested them as two separate groups - and a change the data clearly shows came out as "no significant… |
| [Crosstab & Chi-Square Tool](data-science-cookbook/crosstab-chi2/) | "Compare groups in survey data" - contingency table, chi-square test, effect size, and the exact cells driving the difference. |
| [Four Procedures Are Called the T-Test, and They Do Not Have the Same Error Rate](data-science-cookbook/t-test-variants/) | "We ran a t-test" does not name a procedure. On 50 users against 10 with unequal spread, the textbook t-test calls a… |
| [Four Tests on One 2x2, and the Test You Picked Decided the Launch](data-science-cookbook/proportion-test/) | 0 of 20 converted in control, 4 of 20 in the variant: two standard tests say it moved, two say it did not - and which one you ran decides the launch. |
| [Mann-Whitney Is Not a Robust t-test, It Is a Test of a Different Hypothesis](data-science-cookbook/nonparametric-swap/) | Two defensible tests, one dataset, both significant, opposite conclusions - because "just use Mann-Whitney" swaps the question, not just the method. |
| [No Significant Difference Is Not No Difference, and the n That Makes It One Is Computable](data-science-cookbook/equivalence-test/) | The test found no significant difference and everyone read it as "the two are the same" - but a small study says that about a difference that matters… |
| [Overlapping Error Bars Are Routinely Significant, and on Paired Data the Rule Fails the Other Way](data-science-cookbook/ci-overlap-fallacy/) | "The error bars overlap, so it is not significant" throws away up to half of the real results on the chart - and on paired data it fails the other way. |
| [Parallel Trends Is an Assumption, and the Test for It Has a Power](data-science-cookbook/diff-in-diff/) | We could not randomise this one, so we compared the change in the group that got the policy against the change in the group that did not, and checked… |
| [Sample Size & Power Calculator](data-science-cookbook/sample-size-calc/) | "How many users do we need?" gets asked at the start of every experiment and answered by vibes. |
| [Statistical Test Advisor](data-science-cookbook/stat-test-advisor/) | "Which statistical test do I use?" - describe the data, get the right test (parametric or not), and run it. |
| [Testing an Assumption and Then Choosing a Test Is One Procedure](data-science-cookbook/assumption-pretest-cost/) | "We checked the variances first." Run Levene, then pick Student's or Welch's. |
| [The Control Group Is a Fitted Object, and Its Credential Is the Objective Function](data-science-cookbook/synthetic-control/) | One market got the intervention and there was never going to be a control group, so a weighted average of the other markets is fitted to stand in for… |
| [Two Analysts, One Dataset, Two Verdicts - a p = 0.05 Result Is Evidence for the Null Once n Is Large](data-science-cookbook/bayes-vs-p/) | One analyst reported "significant, p = 0.047", the other ran a Bayesian test on the same numbers and reported "strong evidence of no effect" - and… |
| [Variance Reduction Is a Bet on a Correlation You Already Collected](data-science-cookbook/cuped-variance/) | The test needs six weeks, and somebody says CUPED will halve it. The first claim is arithmetic. |
| [Which Segment Moved the Metric? - Six Segment Scans Over 107 Slices of a Fictional Shop, Scored in Three Worlds With a Known Answer: When Only the Traffic Mix Changed Every Scan Blamed a Segment (0.0% Right, BH Still Flags 14.04 Slices) While Splitting Rate From Mix First Is Right 99.7%, Uncorrected z Flags Something in 98.0% of Quiet Weeks, a 30% Break in a 4.2% Slice Moves the Headline -0.006 pp, and Ranking by Contribution Names the Parent So It Gets Worse as the Break Grows (48.5% at a 50% Drop)](analytics-engineering-bi/segment-mover/) | Conversion fell, the segment scan named a culprit, and nothing about that segment had changed: only the traffic mix had. |


---

## Learn from it

*Fit something, then find out honestly whether it is better than doing nothing.*

| Tool | The problem it was built for |
|------|------------------------------|
| [A Backtest Number Is an Estimate, and the Protocol Decides How Noisy an Estimate](data-science-cookbook/forecast-backtest/) | "The forecast was excellent in-sample" - a single train/test split reports one draw of an origin, and the model that won it was chosen by it. |
| [A Prediction Interval Is a Claim About a Frequency, at a Horizon, in a Regime](data-science-cookbook/prediction-interval/) | "The point forecast is useless" - so the chart gets a 95% band, and the band's claim is never checked, because the check almost nobody runs has almost… |
| [Baseline Model Ladder](ml-engineering-toolkit/baseline-model/) | "We got 0.87 AUC." Compared to what? |
| [Batch Scoring Service](ml-engineering-toolkit/batch-scorer/) | Scoring new data shouldn't be a manual copy-paste ritual. |
| [Churn Predictor](analytics-accelerator/churn-predictor/) | Spot at-risk customers before they leave - ranked risk scores, churn drivers, and an honest model-quality check. |
| [Class Imbalance Toolkit](ml-engineering-toolkit/imbalance-toolkit/) | "Our fraud model ignores the minority class." - a classifier that predicts "not fraud" every time scores 98% accuracy and catches zero fraud. |
| [Classification Threshold Explorer](ml-engineering-toolkit/threshold-explorer/) | A model outputs a probability. A decision needs a cutoff. |
| [Data Leakage Detector](ml-engineering-toolkit/leakage-detector/) | The model scores 0.99 in cross-validation and falls apart in production. That gap is usually leakage. |
| [Feature Engineering Pipeline](ml-engineering-toolkit/feature-factory/) | Every new ML project you rewrite the same impute / scale / one-hot boilerplate, get the column lists slightly wrong, and leak test statistics into… |
| [Feature Importance Explainer](ml-engineering-toolkit/feature-importance/) | "Stakeholders don't trust the model." One importance number is easy to doubt - three that agree is evidence. |
| [General Time Series Forecaster](data-science-cookbook/ts-forecaster/) | "Forecast any metric" - Holt-Winters (trend + seasonality) in pure numpy, with honest backtest accuracy. |
| [Hyperparameter Tuner](ml-engineering-toolkit/hyperparam-tuner/) | We grid-search by hand - nudge n_estimators, re-run a cell, keep whatever looked better. |
| [Mini Model Registry](ml-engineering-toolkit/model-registry/) | "Which model is actually in production?" should have a one-word answer. |
| [Monotone WOE Binning with a Defensible IV](ml-engineering-toolkit/feature-binner/) | Binning a feature and printing its Information Value takes twenty lines. |
| [Probability Calibration Checker](ml-engineering-toolkit/calibration-checker/) | A "0.9" from your model should mean it happens 90% of the time. Often it doesn't. |
| [Recommendation Engine](data-science-cookbook/recommender/) | "We have no 'you may also like'" - item-item collaborative filtering, with an explanation for every recommendation. |
| [Text Classification Trainer](data-science-cookbook/text-classifier/) | "Auto-tag our support tickets" - train a TF-IDF + logistic-regression classifier and route new text by category. |
| [The Regions Do Not Sum to the Forecast - 'Regions Sum to the Forecast' Passed for the Method That Doubled Region Error, Bottom-Up Beat MinT on the National Number in 23 of 30 Worlds, No Method Improved All Three Levels in More Than 2 of 30, and a 15% Cut Stayed a ~15% Miss Under Every Method](data-quality-governance/forecast-reconciliation/) | The national forecast, the region forecasts and the store forecasts were each made on their own and do not add up, so someone forces them to match, and… |
| [Train/Eval Leaderboard](ml-engineering-toolkit/train-eval-harness/) | Model selection is ad-hoc - train a few classifiers, eyeball one accuracy number, ship whichever looked best on one lucky split. |


---

## Get answers out of documents

*The answer is in a 200-page PDF nobody will read.*

| Tool | The problem it was built for |
|------|------------------------------|
| [Chunking Strategy Tester](llmops-genai-platform/chunk-optimizer/) | Bad chunks = bad answers. Prove which chunking strategy retrieves best - on evidence, not vibes. |
| [Competitive Intel Summarizer](document-intelligence/competitive-intel/) | Turn scattered competitor notes into one comparison matrix + strategic takeaways. |
| [Contract Clause Extractor](document-intelligence/contract-extractor/) | Turn a 3-day legal read into a 30-second clause + risk triage. |
| [FAQ Generator from Docs](document-intelligence/faq-generator/) | Stop answering the same question daily - turn your docs into a ready FAQ. |
| [JSON Schema Inference from LLM Outputs](llmops-genai-platform/schema-from-samples/) | Your LLM pipeline returns JSON. Nothing checks it. json.loads is not a contract. |
| [Knowledge Base Builder](document-intelligence/knowledge-base/) | Turn scattered docs into a searchable, cited knowledge base - before the expert leaves. |
| [Meeting Notes Summarizer](document-intelligence/meeting-summarizer/) | "Meetings produce no actionable output" - paste the transcript, get TL;DR + decisions + action items + open questions. |
| [Named Entity Extractor](data-science-cookbook/ner-extractor/) | "Pull the names, orgs, money, and dates out of this text" - structured entities, no heavy model download. |
| [Near-Duplicate Finder for a RAG Corpus](llmops-genai-platform/embedding-dedup/) | A duplicate in a vector index does not cost you storage. It costs you the answer. |
| [PDF Q&A Bot](document-intelligence/pdf-qa-bot/) | "Nobody reads the 200-page policy manual" - upload it, ask questions, get cited answers. |
| [Resume Screener](document-intelligence/resume-screener/) | Rank a stack of resumes by skills fit - a triage aid, not a hiring decision. |
| [Semantic Search Engine](document-intelligence/semantic-search/) | Search by meaning, not just exact words - what Ctrl+F can't do. |
| [Structured Output Enforcer](llmops-genai-platform/structured-extractor/) | Stop your pipeline from crashing when the LLM returns almost-JSON. |


---

## Check the AI is any good

*It sounds right. Sounding right is not a measurement.*

| Tool | The problem it was built for |
|------|------------------------------|
| [A Golden Set Is a Sample of Last Year's Traffic, and Reweighting Cannot See What It Never Sampled](llmops-genai-platform/golden-set-builder/) | We labelled 240 real conversations once, called it our eval set, and a year later it still said 90% while customers were getting 84%. |
| [A Prompt CI Gate Is a Test With a False-Alarm Rate, and Zero Tolerance Is Always Red](llmops-genai-platform/prompt-regression-ci/) | Our prompt CI said eight cases broke on a change that fixed a typo, so we stopped reading it - and then a real regression shipped. |
| [Agent Evaluation Dashboard](ai-agent-workshop/agent-eval-dashboard/) | "We don't know if our agents are actually good." Run a fixed eval suite against two agent versions and get pass rate, quality, latency, and per-category… |
| [An Unchanged Score Is a Net, and McNemar Is Quieter on a Swap Than on No Change](llmops-genai-platform/model-migration-diff/) | We upgraded the model, the eval score didn't move, so we shipped it - and the refunds team said it had stopped working. |
| [Few-Shot Example Selector](llmops-genai-platform/fewshot-selector/) | Stop shipping the same static few-shot examples for every input - pick the ones that actually resemble the query. |
| [Hallucination Detector](llmops-genai-platform/hallucination-checker/) | Flag the claims your RAG answer makes that the retrieved context never supported. |
| [LLM Cost & Token Tracker](llmops-genai-platform/llm-cost-tracker/) | No more surprise API bills - log every call, roll spend up, watch the budget. |
| [LLM Guardrail Filter](llmops-genai-platform/llm-guardrails/) | Model outputs unsafe / off-topic text? Put cheap deterministic checks around it. |
| [LLM Model Router](llmops-genai-platform/llm-router/) | Stop paying frontier-model prices for "what's the capital of France?" |
| [Prompt Linter](llmops-genai-platform/prompt-linter/) | Prompts are the only part of an LLM system that ships with no review gate. |
| [Prompt Registry & Versioning](llmops-genai-platform/prompt-registry/) | Prompts get pasted into random .py files and Slack threads - no history, no diff, no rollback. |
| [RAG Evaluation Harness](llmops-genai-platform/rag-eval/) | You changed the chunking or swapped the embedding model. Did RAG get better or worse? |
| [Semantic Response Cache](llmops-genai-platform/semantic-cache/) | Stop paying for repeated similar queries - reuse an answer when the meaning matches. |
| [The Answer Was Right and the Path Was Not, and Strict Reference Match Reported -1 for a -31 Change](llmops-genai-platform/agent-trajectory-eval/) | Our agent eval said the refund bot got the answer right, and it had sent the refund to the wrong order. |
| [The Citation Does Not Say That - Citation Coverage Rose 24 Points While the Cited Passages Supported 8 Fewer Claims](llmops-genai-platform/citation-verifier/) | We told the model to cite every sentence, citation coverage went from 74% to 98%, and the passages it cited supported 8 points fewer of its claims. |
| [The Fact Was in the Context, and the Model Did Not Read It - Context Recall Said 83% of Needed Facts Were in the Window, 34% of Queries Lost One That Was There, and a 12k Window Scored +9.9 on Recall and -10.6 on Answers](llmops-genai-platform/context-packing/) | Context recall said 83% of the facts the answers needed were in the window, and 34% of the queries lost a fact that was there - more than were lost to… |
| [The Model Is Fine Overall - a Qualified Applicant From the Smaller Group Is Selected 46% vs 66%, Every Fairness Fix Meets One Definition and Breaks Another, None of 56,977 Threshold Pairs Meets All Three, and Fixing the Data Beats Every Threshold](data-quality-governance/disparate-impact/) | The screening model is 78% accurate with an AUC of 0.85, and it selects a qualified applicant from the smaller group 46% of the time against 66% for… |
| [Token & Cost Estimator](llmops-genai-platform/token-cost-estimator/) | Price an LLM feature before you build it - not after the invoice lands. |
| [We Only Know Outcomes for the People We Approved - the Labeled Rows Ranked a Model 6.4 Points Worse on True Repayment First at Every Seed, a Higher Bar Against Group B Became a Model Approving 69% of B vs 39%, IPW Called It a Tie, and a 5% Random-Approval Slice Got Both Right to +/-2.6](data-quality-governance/selective-labels/) | We only ever see repayment for the loans we approved, so every model is trained and judged on past decisions. |
| [What Does a Random-Approval Slice Cost? - Lending Only Where a Challenger Disagrees With Production Ranked the Better Model First for $23k vs $91k Uniform, Day 200's 5% Was a $227k Slice Sized for the Wrong Question, and the Cheap Design Overstates Group B's TPR by 9.5 Points at Any Spend](data-quality-governance/exploration-budget/) | We know a random-approval slice is the only honest way to judge a credit model, and risk wants to know what it costs in bad loans. |


---

## Make it run itself

*The task is small, correct, and done by hand every single week.*

| Tool | The problem it was built for |
|------|------------------------------|
| [Accessibility Checker](mini-saas-products/accessibility-checker/) | We don't test for accessibility until the end - paste HTML and get WCAG-referenced findings, severity levels, and a 0-100 score in seconds. |
| [Airflow DAG Generator](data-engineering-pro/airflow-dag-gen/) | Writing DAG boilerplate is repetitive - describe the pipeline in ~30 lines of YAML and get a validated, ready-to-deploy Airflow DAG. |
| [Auto-README Generator](automation-suite/auto-readme/) | Scan any repo into a structured profile and generate a README - by template offline, or with Claude for richer prose. |
| [Code Review Agent](ai-agent-workshop/code-review-agent/) | "PRs sit unreviewed for days" - an agent that gives every PR an instant first pass so reviewers focus on logic, not nitpicks. |
| [Customer Ticket Router](ai-agent-workshop/ticket-router/) | "Tickets go to the wrong team 40% of the time" - an agent that routes tickets by weighted keyword signal, and escalates to human triage instead of… |
| [Daily Standup Bot](automation-suite/standup-bot/) | One place for the team's standup. Everyone submits yesterday / today / blockers; the bot rolls it into a single… |
| [dbt Model Generator](data-infra-toolkit/dbt-model-generator/) | Writing dbt staging models from scratch is repetitive boilerplate - paste your SQL DDL and get production-ready dbt artifacts instantly. |
| [Email Draft Agent](ai-agent-workshop/email-agent/) | "I spend 2 hours daily on email" - an agent that drafts replies, checks its own work against the original ask, and revises before handing it back. |
| [Markdown to PDF Report](automation-suite/md-to-pdf/) | Write the weekly report in Markdown, get a branded, print-ready PDF - cover header, styled tables, page numbers. |
| [Onboarding Checklist Agent](ai-agent-workshop/onboarding-agent/) | "New hires miss steps, ramp-up takes 3 months" - a multi-step agent that resolves onboarding step dependencies and flags what's overdue or blocked… |
| [Read a Cron Line the Way Cron Reads It](automation-suite/cron-explainer/) | 0 0 13 5 is the line somebody writes for Friday the 13th. |
| [Report Generation Agent](ai-agent-workshop/report-agent/) | Monthly reports take 2 days of copy-paste - a team of role-specialized agents turns a table of metrics into a ready-to-send report in seconds. |
| [Report the Arrival Process a Backoff Creates](automation-suite/retry-schedule/) | backoff(attempt) returns a number of seconds. That is the whole interface, and it is the wrong shape for the problem. |
| [Slack Q&A Agent](ai-agent-workshop/slack-qa-agent/) | People ask the same questions in #general every day - this agent answers them from a knowledge base via RAG, and escalates anything it isn't confident… |
| [SQL Query Formatter](automation-suite/sql-formatter/) | A FastAPI microservice that turns unreadable SQL into a clean house style - and lints it for danger (DELETE with no WHERE) and style (SELECT , implicit… |


---

## Choose, and be able to defend it

*The number is on the screen. Someone still has to decide, and later justify it.*

| Tool | The problem it was built for |
|------|------------------------------|
| [A Decision Log Is an Instrument, and an Instrument Has a Scoring Rule](mini-saas-products/decision-log/) | A decision log without a prediction attached is a diary: it records what was chosen and can never say whether choosing it was any good. |
| [A Guardrail Is a Constraint, and a Constraint Has a Power](analytics-engineering-bi/guardrail-metric/) | Every experiment review has a checklist of counter-metrics. |
| [A Lead Is a Claim About a Lag, and a Lag Has to Be Estimated](analytics-engineering-bi/leading-indicator-finder/) | Revenue lands a month after anyone could have done something about it, so somebody builds a table of candidate upstream metrics, correlates each against… |
| [A Proxy Metric Is a Bet That a Correlation Survives Being Optimised](analytics-engineering-bi/goodhart-detector/) | A proxy metric gets picked because it correlates with the outcome somebody cares about. It becomes a target. |
| [A Target Is a Method Plus a Claim About the Future](analytics-engineering-bi/target-setter/) | Somebody asks what next quarter's number should be, and six people in the room have six defensible answers. |
| [An Invoice Is a Joint Cost, and a Joint Cost Has No Unique Owner](data-engineering-pro/warehouse-cost-attribution/) | Finance forwards the warehouse bill and asks which team spent it. The question sounds like accounting and it is not. |
| [An Ordering Is Not a Schedule](mini-saas-products/cost-of-delay/) | Somebody asks what to do first, so you score the backlog - RICE, or WSJF, or cost-of-delay-over-duration - and the meeting ends with a ranked list. |
| [Capability Map - What This Covers for a Team](mini-saas-products/portfolio-dashboard/) | A catalog is only useful if somebody arriving with a problem can find the thing that solves it. |
| [Cold Storage Was Not Cheaper - Six Fictional Datasets Through Six S3 Lifecycle Policies at AWS List Prices, Billed Day by Day: the Textbook 30/90/180 Rule Promises 74% Off and Delivers 26%, Deep Archive Promises the Most and Comes Third of Five, a Training Set Re-Read Every Two Weeks and Snapshots Kept 35 Days End Up Dearer Than Doing Nothing, a 20 KB Object Repays Its Move to Deep Archive After 19.5 Years, and Choosing per Dataset Cuts 47% With No Read Waiting](data-engineering-pro/storage-tiering/) | The price list said cold storage would cut the bill by three quarters. |
| [Expected Value Is a Number, Not a Decision](mini-saas-products/expected-value-calc/) | Somebody asks which option to take, so you build the spreadsheet: probability times payoff, one row per option, pick the biggest. |
| [Feature Prioritization Tool](mini-saas-products/feature-prioritizer/) | We argue about priorities without data - RICE turns "I feel strongly about X" into a rankable, defensible number. |
| [Is the Data Team Worth It? - A 3.02x Value Case Rebuilt as a 27-Row Assumptions Register: Three Initiatives Claim 144% of One Measured Retention Gain, 96% of the Headline Rests on an Opinion, the Evidence Floor Is 0.54x, Independent Monte Carlo Never Loses Money While Correlated Opinions Give 4.8% Below 1x, Four Opinions Break the Case, and Measuring the Fraud Counterfactual Alone Restores Break-Even](data-engineering-pro/data-roi-model/) | The data team's value slide said 3x, and the CFO could only argue with the total, so nobody learned which part of it was true. |
| [OKR Tracker and Advisor](mini-saas-products/okr-tracker/) | OKRs get set and forgotten - this tracks progress against pace and flags which key results are behind while there's still time to act. |
| [One Query Scanned Four Terabytes - Seven Pre-Flight Guards Judge 21 Queries Before They Run, Scored Against Counted Bytes: Banning SELECT * Lets $109.89 of $144.59 Over-Budget Spend Through, an AND/OR Without Brackets Names dt and Still Reads $18.44, the Plan Plus Parquet Footers Misses Nothing at Five Budgets but Over-Calls a LIMIT 10 by 150.6x, and a Cross Join That Scans $0.03 Builds 19.7M Rows No Byte Budget Can See](data-engineering-pro/query-cost-guard/) | Someone ran one query and it read the whole four-terabyte table. |
| [Product Roadmap Visualizer](mini-saas-products/roadmap-viz/) | Roadmaps are PowerPoints that go stale - generate the roadmap from data instead: a Gantt-style timeline, grouped by lane, colored by status, with a… |
| [Sprint Retrospective Generator](mini-saas-products/retro-generator/) | Retros are unstructured and repetitive - feed in the sprint numbers and get grounded observations and concrete action items in your team's format. |
| [Startup Idea Validator](mini-saas-products/idea-validator/) | We build before we validate - this scores an idea across five dimensions, builds a Lean Canvas, and hands you the cheapest experiment to test your… |
| [The Exercise Works, the Matrix That Scores It Cannot Rank](mini-saas-products/pre-mortem/) | A pre-mortem is cheap and it works: assume the project already failed, then write down why. |
| [The Table Is Two Million Files - The Same 1,000,000 Rows as 8 to 4,096 Parquet Files Through DuckDB and pyarrow, Counted Read by Read: 2 Reads per File Whatever It Holds, So 4,096 Files Cost 8,192 Calls per Full Query ($2,410.31 a Year in Modelled GETs vs $8.32) and 1.59x the Disk, Compaction Costs Exactly One Full Query and Pays Back After 2, and Compacting to One Row Group Reads 5.7x the Bytes for an Hour of Events](data-engineering-pro/small-files-problem/) | The streaming job landed a file a minute for a year, and now every query against the table spends its time asking for footers - nobody can say whether… |
| [Token Cost Is Not the Cost - a Fictional Support Workflow Priced per COMPLETED Task on Four Model Tiers: the Tier 161x Cheaper per Token Costs 5.9x More per Finished Task, Tokens Are 23.1% of the Dear Model's Cost and Under 1% of Every Cheaper Tier's, Two Retries Behind a 70% Validator Nearly Double the Cheap Model's Wrong Answers Reaching Customers (10.13% to 19.34%), the nano>mid>large Cascade Wins Only at a 99% Catch Rate or When an Escape Costs $1 or Less, and premium-large Is Cheapest in All 10 Seeds](data-engineering-pro/llm-unit-economics/) | We picked the model that was 161 times cheaper per token, and every finished ticket cost us almost six times more. |
| [User Story Generator](mini-saas-products/user-story-gen/) | Writing good user stories takes practice - paste raw feature ideas and get INVEST-scored stories with Given/When/Then acceptance criteria. |
| [What Does Fairness Cost? - Parity Cost 4.8 Points Against Past Decisions and Gained 1.6 Against True Merit, an Honest History Prices It at 0.39 Despite a Real Skill Gap, and a 2,000-Row Audit Reads the Same Cost Anywhere From 1.4 to 5.0](data-quality-governance/fairness-accuracy-frontier/) | Everyone says fairness costs accuracy, and nobody has measured how much. |
| [When Should a Human Take Over? - 'Escalate Below 90%' Flooded a 700/Day Team and Cost More Than Never Escalating, Calibrated Per-Segment Pricing Lost to One Cutoff Because Capacity Binds, and a Same-Skill Model With Louder Confidence Cut Escalations to 1.2% While the Bill Rose 27%](llmops-genai-platform/human-escalation-policy/) | We told the AI agent to hand anything under 90% confidence to a person. |


---

### The spine underneath

The tools plug into a control plane built alongside them: identity, permissions, an audit log, a connector layer and orchestration. The [architecture notes](https://phoebefu6.github.io/phoebe-the-builder/wiki/02-architecture.html) walk the design decisions.

*Built in public by Phoebe Fu.*
