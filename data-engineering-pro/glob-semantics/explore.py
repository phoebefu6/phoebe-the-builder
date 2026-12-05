"""The wildcard matched too much: one pattern, fifteen matchers, one real folder tree.

Every matcher runs against a real throwaway tree in a temp dir: bash 3.2 (the macOS /bin/bash) with and without
dotglob / nocaseglob / nullglob, zsh with and without GLOB_DOTS, Python glob (plain, recursive, include_hidden),
pathlib, fnmatch over the file list, pathspec gitwildmatch, git ls-files pathspec (plain and :(glob)), and git's
ignore matching (core.ignorecase as the filesystem set it, and forced false). Every value fictional.
"""

from __future__ import annotations

import fnmatch
import glob
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Set, Tuple, Union

import numpy as np
import pathspec

Result = Union[Set[str], str]  # a set of matched files, or "error: ..."

FIXED_TREE = [
    "sales.csv",
    "data/sales.csv",
    "data/Report.CSV",
    "data/.draft.csv",
    "data/[2026].csv",
    "data/notes.txt",
    "data/archive/old.csv",
    "data/archive/2025/q4.csv",
    "data/.cache/tmp.csv",
    "build/out.csv",
    "logs/app.log",
    "logs/debug/app.log",
    ".env",
]

PATTERNS = ["*.csv", "data/*.csv", "**/*.csv", "data/**", "data/[2026].csv", "*.CSV", "**/app.log"]


def make_tree(root: str, files: List[str]) -> None:
    for f in files:
        p = Path(root, f)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n")


def all_files(root: str) -> List[str]:
    out = []
    for d, _, fs in os.walk(root):
        if ".git" in Path(d).relative_to(root).parts:
            continue
        out += [Path(d, f).relative_to(root).as_posix() for f in fs]
    return sorted(out)


def _shell(argv: List[str], root: str, script: str) -> Result:
    try:
        p = subprocess.run(argv + [script], cwd=root, capture_output=True, text=True)
    except FileNotFoundError:  # e.g. no zsh on a Linux CI runner
        return f"error: {argv[0]} not installed"
    if p.returncode != 0 and not p.stdout:
        return "error: " + (p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1][-60:]
    return {x[2:] if x.startswith("./") else x for x in p.stdout.splitlines() if x}


def bash(opts: str) -> Callable[[str, str], Result]:
    def run(root: str, pat: str) -> Result:
        pre = f"shopt -s {opts}; " if opts else ""
        return _shell(["/bin/bash", "-c"], root, pre + f'for f in {pat}; do [ -f "$f" ] && printf "%s\\n" "$f"; done; true')

    return run


def zsh(opts: str) -> Callable[[str, str], Result]:
    def run(root: str, pat: str) -> Result:
        pre = f"setopt {opts}; " if opts else ""
        return _shell(["zsh", "-f", "-c"], root, pre + f'for f in {pat}; do [ -f "$f" ] && printf "%s\\n" "$f"; done; true')

    return run


def py_glob(**kw: bool) -> Callable[[str, str], Result]:
    def run(root: str, pat: str) -> Result:
        return {Path(x).as_posix() for x in glob.glob(pat, root_dir=root, **kw) if os.path.isfile(os.path.join(root, x))}

    return run


def py_pathlib(root: str, pat: str) -> Result:
    return {p.relative_to(root).as_posix() for p in Path(root).glob(pat) if p.is_file()}


def py_fnmatch(root: str, pat: str) -> Result:
    return {f for f in all_files(root) if fnmatch.fnmatch(f, pat)}


def py_pathspec(root: str, pat: str) -> Result:
    spec = pathspec.GitIgnoreSpec.from_lines([pat])
    return set(spec.match_files(all_files(root)))


def git_repo(root: str) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)


def _git(root: str, args: List[str]) -> Result:
    p = subprocess.run(["git", "-c", "core.quotepath=off"] + args, cwd=root, capture_output=True, text=True)
    if p.returncode != 0:
        return "error: " + p.stderr.strip()[-60:]
    return {x for x in p.stdout.split("\0") if x}


def git_pathspec(magic: str) -> Callable[[str, str], Result]:
    def run(root: str, pat: str) -> Result:
        return _git(root, ["ls-files", "-z", "--", magic + pat])

    return run


def git_ignore(ignorecase: str) -> Callable[[str, str], Result]:
    def run(root: str, pat: str) -> Result:
        Path(root, ".git/info/exclude").write_text(pat + "\n")
        pre = ["-c", f"core.ignorecase={ignorecase}"] if ignorecase else []
        return _git(root, pre + ["ls-files", "-z", "-c", "-i", "--exclude-standard"])

    return run


MATCHERS: Dict[str, Callable[[str, str], Result]] = {
    "bash 3.2": bash(""),
    "bash nullglob": bash("nullglob"),
    "bash dotglob": bash("dotglob nullglob"),
    "bash nocaseglob": bash("nocaseglob nullglob"),
    "zsh": zsh(""),
    "zsh GLOB_DOTS": zsh("GLOB_DOTS NULL_GLOB"),
    "glob.glob": py_glob(),
    "glob recursive": py_glob(recursive=True),
    "glob +hidden": py_glob(recursive=True, include_hidden=True),
    "pathlib.glob": py_pathlib,
    "fnmatch": py_fnmatch,
    "pathspec (gitignore)": py_pathspec,
    "git ls-files": git_pathspec(""),
    "git :(glob)": git_pathspec(":(glob)"),
    "git ignore (fs case)": git_ignore(""),
    "git ignore case=false": git_ignore("false"),
}


def fs_case_insensitive(root: str) -> bool:
    Path(root, "probe.case").write_text("")
    hit = os.path.exists(os.path.join(root, "PROBE.CASE"))
    os.remove(os.path.join(root, "probe.case"))
    return hit


def run_all(root: str, patterns: List[str]) -> Dict[str, Dict[str, Result]]:
    git_repo(root)
    return {pat: {m: fn(root, pat) for m, fn in MATCHERS.items()} for pat in patterns}


def fixed_probe() -> Dict[str, object]:
    root = tempfile.mkdtemp(prefix="globsem_")
    try:
        ci = fs_case_insensitive(root)
        make_tree(root, FIXED_TREE)
        res = run_all(root, PATTERNS)
        return {"case_insensitive_fs": ci, "results": res}
    finally:
        shutil.rmtree(root)


# --- a fictional 2,000-file repository ------------------------------------------------------------
DIRS = ["data", "data/archive", "data/archive/2025", "exports", "exports/eu", "src", "tests/fixtures", "notebooks"]
KINDS = ["nested", "top level", "hidden file", "in hidden dir", "upper-case .CSV"]


def make_repo(rng: np.random.Generator, n: int = 2000) -> Tuple[List[str], Dict[str, str]]:
    """Files plus the kind of every CSV (non-CSV files have no kind). Names are unique case-insensitively."""
    files, kind = [], {}
    for i in range(n):
        ext = rng.choice(["csv", "txt", "log", "py"], p=[0.5, 0.2, 0.15, 0.15])
        r = rng.random()
        d = str(rng.choice(DIRS))
        name = f"f{i:04d}.{ext}"
        k = "nested" if d.count("/") or d != "data" else "data top"
        if ext == "csv":
            if r < 0.08:
                d, k = "", "top level"
            elif r < 0.16:
                name, k = "." + name, "hidden file"
            elif r < 0.24:
                d, k = d + "/.cache", "in hidden dir"
            elif r < 0.34:
                name, k = name[:-3] + "CSV", "upper-case .CSV"
        f = f"{d}/{name}" if d else name
        files.append(f)
        if ext == "csv":
            kind[f] = k
    return files, kind


def intents(files: List[str], kind: Dict[str, str]) -> Dict[str, Tuple[str, Set[str]]]:
    """What the job owner meant. A: every CSV in the repo, any case, hidden ones included.
    B: CSVs directly in data/ (not in a subfolder, not hidden)."""
    a = set(kind)
    b = {f for f in kind if f.count("/") == 1 and f.startswith("data/") and not f.split("/")[1].startswith(".")}
    return {"every CSV": ("**/*.csv", a), "CSVs directly in data/": ("data/*.csv", b)}


def scored(seed: int) -> Dict[str, object]:
    rng = np.random.default_rng(seed)
    files, kind = make_repo(rng)
    root = tempfile.mkdtemp(prefix="globrepo_")
    try:
        make_tree(root, files)
        git_repo(root)
        out: Dict[str, object] = {"files": len(files), "csv": len(kind), "intents": {}}
        for label, (pat, want) in intents(files, kind).items():
            row = {"pattern": pat, "want": len(want), "by_kind_want": _by_kind(want, kind), "matchers": {}}
            for m, fn in MATCHERS.items():
                got = fn(root, pat)
                if isinstance(got, str):
                    row["matchers"][m] = {"error": got}
                    continue
                miss, extra = want - got, got - want
                row["matchers"][m] = {
                    "matched": len(got),
                    "missed": len(miss),
                    "extra": len(extra),
                    "missed_by_kind": _by_kind(miss, kind),
                    "extra_by_kind": _by_kind(extra, kind),
                }
            out["intents"][label] = row
        return out
    finally:
        shutil.rmtree(root)


def _by_kind(fs: Set[str], kind: Dict[str, str]) -> Dict[str, int]:
    c: Dict[str, int] = {}
    for f in fs:
        k = kind.get(f, "not a CSV")
        c[k] = c.get(k, 0) + 1
    return dict(sorted(c.items()))


def _key(r: Result) -> object:
    return "error" if isinstance(r, str) else sorted(r)


def disagreements(res: Dict[str, Dict[str, Result]]) -> Tuple[int, int]:
    """Pattern x matcher-pair cells where two matchers return different sets (errors count as their own answer)."""
    names = list(next(iter(res.values())))
    diff = total = 0
    for row in res.values():
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = row[names[i]], row[names[j]]
                total += 1
                diff += _key(a) != _key(b)
    return diff, total
