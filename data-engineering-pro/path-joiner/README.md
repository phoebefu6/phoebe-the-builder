# The Path Escaped the Directory

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/path-joiner/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/path-joiner/demo.ipynb)

> The upload service saved files at join(base, name) and checked the result started with the upload folder; a file called ../uploads-old/secret.txt passed the check, and so did every name routed through a symlink.

![path joiner](path_joiner.png)

## The short version

This build sends twelve awkward upload names through ten path joiners (Python `os.path.join`, `pathlib`, an
f-string, `normpath`, the Windows variants, werkzeug `safe_join`, and Node `path.join` / `path.resolve` /
`path.win32.join`), then runs six containment guards over a fictional stream of 2,000 upload names (seeded
`Generator(218)`, 407 hostile) against a real temporary folder tree that contains one symlink. Ground truth is what
the operating system would open. Every number is in `evidence.txt`.

| guard | hostile names let out (of 407) | legit names refused (of 1,593) | over 30 seeds |
|---|---|---|---|
| `join(base, name).startswith(base)` | **312** | 0 | 297-372 out |
| `normpath(join(...)).startswith(base)` | **124** (sibling `uploads-old` + symlink) | 0 | 111-171 out |
| reject `..` and a leading `/` | 69 (symlink) | **123** (`v1..2_final.csv`) | 59-101 out, 89-142 refused |
| `commonpath` on the normalised path | 69 (symlink) | 0 | 59-101 out |
| werkzeug `safe_join` | 69 (symlink) | 0 | 59-101 out |
| `Path(base, name).resolve().is_relative_to(Path(base).resolve())` | **0** | 0 | 0 out |

## What it found

- **Same call, two answers.** `os.path.join('/srv/uploads', '/etc/passwd')` returns `/etc/passwd`: an absolute
  second argument throws the base away, in `pathlib` too. Node's `path.join` returns `/srv/uploads/etc/passwd`;
  Node's `path.resolve` behaves like Python. Code ported between the two changes its security properties silently.
- **Joining never removes `..`.** The OS collapses it at open time. Checking the raw joined string lets 312 of 407
  hostile names out: every traversal, plus the sibling and symlink names. Only absolute names (95) are caught,
  because the join already threw the base away.
- **The prefix bug.** After `normpath`, `startswith('/srv/uploads')` still accepts `/srv/uploads-old/secret.txt`:
  55 names. `commonpath` fixes it.
- **No string check can see a symlink.** `commonpath`, werkzeug `safe_join` and the `..` blacklist all accept
  `shared/secret.txt` where `shared` links outside the folder: 69 names, 59-101 over 30 seeds. Only
  `resolve().is_relative_to` catches them (it is also the ground truth here, by definition, so read its zero as
  "agrees with the OS", not as an independent score).
- **The blacklist breaks real names.** Rejecting any `..` refuses 123 legit files like `v1..2_final.csv`.
- **Backslash depends on the server.** `..\..\etc\passwd` is a literal filename on Linux (harmless, inside) and a
  traversal under `ntpath` / `PureWindowsPath` / Node `path.win32.join`. A drive path `C:\Windows\win.ini` replaces
  the base under the Windows joiners only.
- **Rewriting is safe but lossy.** `os.path.basename` and werkzeug `secure_filename` put all 407 hostile names
  inside the folder, and change 410 and 668 of 1,593 legit names (flattened folders, stripped accents and spaces).
- **URLs have their own version.** `urljoin('https://cdn.example.com/assets', 'logo.png')` drops `assets` (no
  trailing slash), a `//evil.example.net/...` ref changes the host in both `urljoin` and Node `new URL`, and
  `posixpath.join` on a URL loses the host entirely for a ref with a leading slash.
- Negative: percent-encoded dots (`%2e%2e/`) and `~` are plain filename characters to every joiner; they only
  become dangerous if something URL-decodes or shell-expands the name later.

## Business Impact
- **Before:** a path guard passes code review and unit tests built from `../../etc/passwd`; a sibling folder or a
  symlink added by ops opens the hole later.
- **After:** one run shows which joiner and guard your stack uses, and the one-line fix:
  `Path(base, name).resolve().is_relative_to(Path(base).resolve())`.
- **Estimated ROI:** one avoided path-traversal finding (typically 1-3 days of triage, fix and re-test).

## Tech Stack
Python (posixpath, ntpath, pathlib, urllib), werkzeug, Node 22 (path, URL), numpy, matplotlib, Streamlit.

## Demo

**[Run the interactive demo notebook ->](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (type a name, see every joiner and guard):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Rebuild everything: `python3 evidence.py && python3 make_chart.py && python3 build_notebook.py && python3 -m nbconvert --to notebook --execute demo.ipynb --output demo.ipynb && python3 -m pytest -q`

Without Node, the three Node joiners are skipped and their test is marked skip.

## Learning Connection
Built while studying secure file handling (OWASP path traversal) alongside the data-engineering serialisation series.
Applies: reading what a library call actually returns before trusting a guard built on it.

## Impact Note
- **Who benefits:** engineers writing upload, export or report-download endpoints; reviewers of path guards.
- **Potential risks:** the hostile names are textbook examples, not an exhaustive attack list; a guard that passes
  here can still fail on a race (the file is swapped between check and open) or on case-insensitive filesystems.
