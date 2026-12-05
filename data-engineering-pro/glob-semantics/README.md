# The Wildcard Matched Too Much

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/glob-semantics/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/glob-semantics/demo.ipynb)

> The export job said `data/*.csv` in bash and picked up 78 files; ported to Python with fnmatch it picked up 293, and the "every CSV" job written as `**/*.csv` on a Mac found 319 of 1,021.

![glob semantics](glob_semantics.png)

## The short version

This build runs seven patterns through sixteen matchers on a real 13-file folder tree: macOS `/bin/bash` 3.2
(plain, `nullglob`, `dotglob`, `nocaseglob`), zsh (plain and `GLOB_DOTS`), Python `glob.glob` (plain, `recursive`,
`include_hidden`), `pathlib.glob`, `fnmatch` over the file list, the `pathspec` gitignore spec, `git ls-files`
(plain and `:(glob)`), and git's own ignore matching (with `core.ignorecase` as `git init` set it, and forced
`false`). Then it scores two job intents on a fictional 2,000-file repo (seeded `Generator(219)`, 1,021 CSVs) and
30 more seeds. 519 of 840 matcher-pair comparisons disagree. Every number is in `evidence.txt`.

| matcher | `**/*.csv`, every CSV (1,021) | `data/*.csv`, CSVs directly in data/ (92) | why |
|---|---|---|---|
| bash 3.2 / `glob.glob` | **319** found | 78 found | no globstar: `**` is `*`, one folder deep; dotfiles and `.CSV` skipped |
| zsh / `glob(recursive=True)` | 735 | 78 | recursive, but skip dotfiles |
| `fnmatch` / `git ls-files` | 821 | **293** (215 extra) | `*` crosses `/`; `**/` needs a slash, so 96 top-level CSVs are missed |
| `pathlib` / `pathspec` / `git :(glob)` / `glob +hidden` | 917 | 85 (+7 dotfiles) | recursive, dotfiles in, case-sensitive |
| `bash nocaseglob` | 378 | **92, exact** | case-insensitive, still no globstar |
| git ignore, `core.ignorecase=true` (macOS default) | **1,021, exact** | 99 (+7 dotfiles) | ignore rules follow the filesystem's case |

Over 30 seeds the order never changes: bash 3.2 misses 631-706 of the CSVs, fnmatch adds 201-254 files to
`data/*.csv`, and no case-sensitive matcher is exact in any run.

## What it found

- **macOS bash has no `**`.** `/bin/bash` is 3.2; `globstar` arrived in bash 4. `**/*.csv` silently means
  `*/*.csv`, identical to Python `glob.glob` without `recursive=True`: 319 of 1,021 CSVs.
- **`fnmatch` is a string matcher, not a path matcher.** Its `*` crosses `/`, so `data/*.csv` matches
  `data/archive/2025/q4.csv`. A plain `git ls-files -- 'data/*.csv'` pathspec does the same; `:(glob)` does not.
- **Dotfiles split Python in two.** `glob(recursive=True)` skips `.draft.csv` and anything under `.cache/` (182 files);
  `pathlib.glob` includes them. `include_hidden=True` (3.11+) makes `glob` agree with `pathlib`.
- **`pathlib.glob('data/**')` returns folders only** on Python 3.11, so a "files under data/" filter gets nothing.
- **An unmatched glob is not an empty glob.** `data/[2026].csv` is a character class that matches nothing; bash then
  passes the pattern through as a literal word, which is the real file `[2026].csv`. zsh stops with "no matches
  found". Every Python matcher returns nothing.
- **gitignore case depends on where you ran `git init`.** On this Mac, `*.csv` in `.gitignore` also ignores
  `Report.CSV`; on Linux it would not. The `pathspec` library, which implements gitignore rules, is case-sensitive
  either way, so a Python pre-commit check and git disagree on the same file.
- Negative: `**/app.log` agrees across every recursive matcher; the disagreements are all dotfiles, case, depth zero
  and `*` crossing `/`.

## Business Impact
- **Before:** a pattern moves from a shell script to Python, a `.gitignore`, a CI `paths:` filter or a cloud
  storage prefix, and nobody re-checks what it matches. Exports silently miss files or ship extra ones.
- **After:** one run on your own tree shows every matcher's answer side by side, before the port.
- **Estimated ROI:** one avoided wrong-file incident (a missing upload, a leaked hidden file, a skipped CI job);
  typically half a day to a day of tracing.

## Tech Stack
Python (glob, pathlib, fnmatch), pathspec, bash, zsh, git, numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (edit the tree and the pattern, see all sixteen answers):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything: `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

Results were produced on macOS (bash 3.2, case-insensitive APFS). On Linux, `/bin/bash` is 5.x (still no
`globstar` unless enabled) and the filesystem is case-sensitive, so the `git ignore (fs case)` row matches
`case=false`.

## Learning Connection
Built while studying data-pipeline file discovery alongside the data-engineering serialisation series.
Applies: testing what a library call actually returns on real files before trusting a port.

## Impact Note
- **Who benefits:** data engineers writing ingestion globs, CI path filters and cleanup scripts; reviewers of
  `.gitignore` and `.dockerignore` changes.
- **Potential risks:** the "intended" sets are one reasonable definition (hidden files and `.CSV` counted as CSVs);
  your intent may differ, so read the by-kind columns rather than the totals. Cloud storage prefixes, `.dockerignore`
  and CI `paths:` filters each have their own rules and are not measured here.
