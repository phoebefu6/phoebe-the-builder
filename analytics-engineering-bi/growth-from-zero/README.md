# Growth Is Infinite

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/analytics-engineering-bi/growth-from-zero/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=analytics-engineering-bi/growth-from-zero/demo.ipynb)

> A product line cut its loss in half and the report printed -50%. Another doubled its loss and the report printed +100% growth.

![left: 56 loss-making product lines, where the usual growth formula prints a fall for every line whose profit rose and growth for every line whose loss deepened, and the absolute-base formula points the right way; right: the average growth headline from eight readers of the same 300 lines, from +18.0% for the total to +937.3%, inf and NaN](growth_audit.png)

## The short version

Percent change is `(new - old) / old`, and it stops meaning anything when the base is zero or negative. Six
conventions and seven real readers (Python 3.11, NumPy 1.26.4, pandas 2.1.4, polars 1.41.2, DuckDB 1.5.3, SQLite 3.51.1
with REAL and with INTEGER columns) were given the same changes, then a fictional portfolio of 300 product lines.
Every number is in `evidence.txt`.

| old -> new | usual formula | absolute base | midpoint | what the readers return |
|---|---|---|---|---|
| 40 -> 50 | +25.0% | +25.0% | +22.2% | +25.0%; SQLite INTEGER **+0.0%** |
| 0 -> 50 | +inf | +inf | +200.0% | Python ZeroDivisionError; NumPy, pandas, polars, DuckDB +inf; SQLite NULL |
| 0 -> 0 | NaN | NaN | +0.0% | error, NaN or NULL |
| -20 -> -10 (loss halved) | **-50.0%** | +50.0% | +66.7% | -50.0%; SQLite INTEGER +0.0% |
| -20 -> -40 (loss doubled) | **+100.0%** | -100.0% | -66.7% | +100.0% everywhere |
| -20 -> 30 | **-250.0%** | +250.0% | +200.0% | -250.0%; SQLite INTEGER -200.0% |

## What it found

- **A negative base flips the sign every time.** The usual formula points the wrong way on 56 of 56 loss-making
  lines. It is not an edge case of those lines, it is all of them.
- **Filling blanks with zero is the worst repair.** `COALESCE(growth, 0)` keeps the 56 wrong signs and prints 0% for
  the 37 new lines, so only 207 of 300 lines point the right way. Blanking every base at or below zero is never
  wrong and gives no answer for 102 lines.
- **The headline average is whatever the tool makes of infinity.** Total profit grew +18.0%. The average of the
  growth column is +inf in pandas, NaN in NumPy, polars and DuckDB, +937.3% in SQLite and in DuckDB with `NULLIF`,
  +931.9% with INTEGER columns and +793.6% with blanks as zero. Six figures from eleven readers.
- **Eighteen tiny lines own the average.** Lines with a base under $200 hold 0.031% of last year's profit. Without
  them the +937.3% average is -0.1%.
- **A filter keeps the wrong lines.** 121 lines truly rose by more than 20%. `growth > 0.2` in pandas passes 120:
  22 are losses that got deeper and 23 real risers are missing. polars and DuckDB pass 129, because they sort NaN
  above every number and the 9 dormant lines get in. SQLite drops every new line (83), and with INTEGER columns
  passes 21. A plain Python loop stops at row 1 with ZeroDivisionError.
- **The top 10 is row order.** 37 new lines tie at +inf, so "the ten fastest-growing lines" is the first ten of
  them. No convention's top 10 shares more than 1 line with the top 10 by dollars (median gain 9,960 to 11,524 against
  59,590).
- **You cannot tell which convention a report used from normal rows.** On 180 of 300 lines five of the six
  conventions print the same figure. A loss-making line narrows it to 2, a new line settles it.
- **SQLite with INTEGER columns returns +0.0% for anything short of doubling.** 40 to 50 is 0.

**Negative results and limits.** On a positive base well away from zero there is nothing to fix: every convention
but midpoint agrees. Midpoint is the only one that is never blank and never wrong in sign, and it pays for that:
every new line prints +200.0% whether it earned 2,146 or 197,680, 46 of 300 lines sit at the +/-200% limit, and on
ordinary lines it differs from the usual figure by 3.49 pp on average (23.42 pp at most). Written without absolute
values it breaks too: all 3 lines that went from loss to profit print a fall, as large as -879%. The portfolio is
invented, so the counts are examples; the share of wrong signs is simply the share of loss-making lines you have.

**Not run here.** Excel, spreadsheets and BI tools (which often print blank, `#DIV/0!` or "n/m") were not run. Log
change is left out because it has no value for a zero or negative number.

## Business Impact
- **Before:** a turnaround shows as a decline, a new product shows as blank or infinite, and the average growth on
  the summary slide depends on the tool that made it.
- **After:** the rule for zero and negative bases is chosen once and printed next to the column; headlines use the
  growth of the total; ranking uses dollars.
- **Estimated ROI:** an assumption, not a measurement: one wrong call avoided each time a loss-making or new line
  appears in a growth ranking.

## Tech Stack
Python, DuckDB, SQLite, pandas, polars, NumPy, matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type any two numbers):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying analytics engineering and metric design.
Applies: percent change conventions, NULL / NaN / inf handling across engines, ratio-of-sums against mean-of-ratios.

## Impact Note
- **Who benefits:** analysts and finance partners who publish growth columns, and anyone who reads a "fastest
  growing" list.
- **Potential risks:** the convention can be picked after the fact to make a loss-making unit look better. Choose it
  before looking at the numbers.
