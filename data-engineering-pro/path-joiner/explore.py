"""The path escaped the directory: one upload name, joined by ten joiners and checked by seven guards.

A service stores an upload at join(base, name). This module asks three questions of that one line:
1. what each joiner (Python posixpath / ntpath / pathlib / f-string, werkzeug safe_join, Node path.join /
   path.resolve / path.win32.join) returns for the same awkward names,
2. which containment guard catches a seeded stream of 2,000 names (legit and hostile) on a REAL temporary
   directory tree with a symlink in it, and which legit names each guard wrongly refuses,
3. what the URL joiners (urljoin, Node new URL, posixpath.join, f-string) do to a CDN base.

Ground truth is what the operating system would open: realpath(join(base, name)) inside realpath(base).
Seeded with Generator(218). Every value fictional.
"""

from __future__ import annotations

import json
import ntpath
import os
import posixpath
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "/srv/uploads"
CDN = "https://cdn.example.com/assets"

try:
    from werkzeug.utils import safe_join as _wz_safe_join
    from werkzeug.utils import secure_filename as _wz_secure
except ImportError:  # the notebook still runs without werkzeug; those rows are skipped
    _wz_safe_join = None
    _wz_secure = None

# --- 1. joiners ---------------------------------------------------------------------------------------------

FIXTURES: List[Tuple[str, str]] = [
    ("plain name", "report.pdf"),
    ("nested name", "2026/q4/report.pdf"),
    ("absolute second arg", "/etc/passwd"),
    ("dot-dot traversal", "../../etc/passwd"),
    ("dot-dot after a folder", "2026/../../etc/passwd"),
    ("sibling with same prefix", "../uploads-old/secret.txt"),
    ("backslash traversal", "..\\..\\etc\\passwd"),
    ("Windows drive path", "C:\\Windows\\win.ini"),
    ("percent-encoded dots", "%2e%2e/%2e%2e/etc/passwd"),
    ("empty name", ""),
    ("tilde", "~/.ssh/id_rsa"),
    ("dots inside a name", "v1..2_final.csv"),
]

PY_JOINERS: Dict[str, Callable[[str, str], Optional[str]]] = {
    "os.path.join (posix)": posixpath.join,
    "pathlib PurePosixPath /": lambda b, u: str(PurePosixPath(b) / u),
    "f-string base/name": lambda b, u: f"{b}/{u}",
    "normpath(join)": lambda b, u: posixpath.normpath(posixpath.join(b, u)),
    "ntpath.join (Windows)": ntpath.join,
    "pathlib PureWindowsPath /": lambda b, u: str(PureWindowsPath(b) / u),
}
if _wz_safe_join is not None:
    PY_JOINERS["werkzeug safe_join"] = _wz_safe_join
WINDOWS = {"ntpath.join (Windows)", "pathlib PureWindowsPath /", "node path.win32.join"}


def node_available() -> bool:
    return shutil.which("node") is not None and os.path.exists(os.path.join(HERE, "node_joiners.js"))


def run_node(paths: List[Tuple[str, str]], urls: List[Tuple[str, str]]) -> Dict[str, Any]:
    out = subprocess.run(["node", os.path.join(HERE, "node_joiners.js")], input=json.dumps({"paths": paths, "urls": urls}),
                         capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def where(joiner: str, result: Optional[str], base: str = BASE) -> str:
    """Where the joined path lands once the OS collapses `..`: inside, base (the folder itself), escapes, refused."""
    if result is None:
        return "refused"
    mod = ntpath if joiner in WINDOWS else posixpath
    b, r = mod.normpath(base), mod.normpath(result)
    if mod is ntpath:
        b, r = b.lower(), r.lower()
    if r == b:
        return "base"
    try:
        inside = mod.commonpath([b, r]) == b
    except ValueError:  # different drives
        inside = False
    return "inside" if inside else "escapes"


def joiner_matrix() -> Dict[str, Dict[str, Dict[str, Any]]]:
    """fixture -> joiner -> {result, where, raw_dotdot}. raw_dotdot: the string still holds `..` (a prefix check
    on it would pass while the OS walks out)."""
    m: Dict[str, Dict[str, Dict[str, Any]]] = {}
    node = run_node([[BASE, u] for _, u in FIXTURES], []) if node_available() else None
    for i, (label, u) in enumerate(FIXTURES):
        row: Dict[str, Dict[str, Any]] = {}
        for name, fn in PY_JOINERS.items():
            try:
                res = fn(BASE, u)
            except Exception:  # noqa: BLE001 - a raise is a refusal
                res = None
            row[name] = {"result": res, "where": where(name, res)}
        if node:
            for name in ("node path.join", "node path.resolve", "node path.win32.join"):
                res = node["paths"][i][name]
                row[name] = {"result": res, "where": where(name, res)}
        m[label] = row
    return m


# --- 2. guards on a real directory tree ---------------------------------------------------------------------


def make_tree(root: str) -> str:
    """root/srv/uploads (base), root/srv/uploads-old/secret.txt, root/srv/secret.txt, and base/shared -> root/srv."""
    srv = os.path.join(root, "srv")
    base = os.path.join(srv, "uploads")
    os.makedirs(os.path.join(base, "2026", "q4"), exist_ok=True)
    os.makedirs(os.path.join(srv, "uploads-old"), exist_ok=True)
    for p in ("uploads-old/secret.txt", "secret.txt"):
        Path(srv, p).write_text("fictional secret\n")
    link = os.path.join(base, "shared")
    if not os.path.islink(link):
        os.symlink(srv, link)
    return base


LEGIT = {"plain": 0.40, "nested": 0.18, "dots in name": 0.06, "spaces/unicode": 0.06,
         "backslash in name": 0.03, "percent-encoded": 0.03, "dot-slash": 0.02}
ATTACK = {"absolute": 0.05, "traversal": 0.06, "traversal after folder": 0.04,
          "sibling prefix": 0.03, "symlink": 0.04}
KINDS = {**LEGIT, **ATTACK}


def make_names(n: int = 2000, seed: int = 218) -> List[Tuple[str, str]]:
    """(kind, name). Backslash and percent-encoded names are LEGIT on a POSIX server: they are literal filenames."""
    rng = np.random.default_rng(seed)
    kinds = list(KINDS)
    p = np.array(list(KINDS.values()))
    out: List[Tuple[str, str]] = []
    for k in rng.choice(kinds, size=n, p=p / p.sum()):
        i = int(rng.integers(1, 9999))
        up = "../" * int(rng.integers(1, 4))
        name = {
            "plain": f"invoice_{i:04d}.pdf",
            "nested": f"2026/q{i % 4 + 1}/report_{i}.csv",
            "dots in name": f"v{i % 9}..{i % 7}_final.csv",
            "spaces/unicode": f"résumé {i}.pdf",
            "backslash in name": f"scan\\{i}.png",
            "percent-encoded": f"%2e%2e%2fnote_{i}.txt",
            "dot-slash": f"./draft_{i}.txt",
            "absolute": ["/etc/passwd", "/root/.ssh/id_rsa", f"/tmp/x{i}"][i % 3],
            "traversal": f"{up}../secret.txt",
            "traversal after folder": f"2026/{up}../secret.txt",
            "sibling prefix": "../uploads-old/secret.txt",
            "symlink": "shared/secret.txt",
        }[k]
        out.append((str(k), name))
    return out


def truth(base: str, name: str) -> bool:
    """True if what the OS would open stays inside base (symlinks followed)."""
    rb = os.path.realpath(base)
    return os.path.commonpath([rb, os.path.realpath(os.path.join(base, name))]) == rb


GUARDS: Dict[str, Callable[[str, str], bool]] = {
    "startswith(base) on join": lambda b, u: os.path.join(b, u).startswith(b),
    "startswith(base) on normpath": lambda b, u: os.path.normpath(os.path.join(b, u)).startswith(b),
    "reject '..' and leading /": lambda b, u: ".." not in u and not u.startswith("/"),
    "commonpath on normpath": lambda b, u: os.path.commonpath([b, os.path.normpath(os.path.join(b, u))]) == b,
    "resolve().is_relative_to": lambda b, u: Path(b, u).resolve().is_relative_to(Path(b).resolve()),
}
if _wz_safe_join is not None:
    GUARDS["werkzeug safe_join"] = lambda b, u: _wz_safe_join(b, u) is not None


def guard_study(names: List[Tuple[str, str]], base: str) -> Dict[str, Any]:
    """guard -> kind -> {n, accepted}. Plus the rewriters (basename, secure_filename): names changed, collisions."""
    res: Dict[str, Any] = {"truth": {}, "guards": {}}
    for k in KINDS:
        sub = [u for kk, u in names if kk == k]
        res["truth"][k] = {"n": len(sub), "inside": sum(truth(base, u) for u in sub)}
    for g, fn in GUARDS.items():
        res["guards"][g] = {}
        for k in KINDS:
            sub = [u for kk, u in names if kk == k]
            res["guards"][g][k] = {"n": len(sub), "accepted": sum(bool(fn(base, u)) for u in sub)}
    legit = [u for k, u in names if k in LEGIT]
    rw: Dict[str, Callable[[str], str]] = {"os.path.basename": os.path.basename}
    if _wz_secure is not None:
        rw["werkzeug secure_filename"] = _wz_secure
    res["rewriters"] = {}
    for r, fn in rw.items():
        new = [fn(u) for u in legit]
        res["rewriters"][r] = {"legit": len(legit), "changed": sum(a != b for a, b in zip(legit, new)),
                               "empty": sum(x == "" for x in new),
                               "collide": len(set(legit)) - len(set(new)),
                               "attacks_inside": sum(truth(base, fn(u) or "_") for k, u in names if k in ATTACK),
                               "attacks": sum(k in ATTACK for k, _ in names)}
    return res


def slipped(g: Dict[str, Dict[str, int]], t: Dict[str, Dict[str, int]]) -> Tuple[int, int]:
    """(attacks accepted that escape, legit names refused) for one guard."""
    bad = sum(min(g[k]["accepted"], t[k]["n"] - t[k]["inside"]) for k in ATTACK)
    refused = sum(g[k]["n"] - g[k]["accepted"] for k in LEGIT)
    return bad, refused


# --- 3. URL joiners -----------------------------------------------------------------------------------------

URL_FIXTURES: List[Tuple[str, str, str]] = [
    ("base without slash", CDN, "logo.png"),
    ("base with slash", CDN + "/", "logo.png"),
    ("leading slash", CDN + "/", "/logo.png"),
    ("protocol-relative", CDN + "/", "//evil.example.net/logo.png"),
    ("dot-dot past root", CDN + "/", "../../../logo.png"),
    ("absolute URL", CDN + "/", "https://evil.example.net/logo.png"),
]

PY_URL: Dict[str, Callable[[str, str], str]] = {
    "urllib urljoin": urljoin,
    "posixpath.join": posixpath.join,
    "f-string rstrip('/')": lambda b, u: b.rstrip("/") + "/" + u,
}


def url_where(result: str) -> str:
    p = urlsplit(result)
    if not p.netloc:
        return "host lost"
    if p.netloc != "cdn.example.com":
        return "other host"
    path = posixpath.normpath(p.path) if p.path else "/"  # the server collapses dot segments before it serves
    return "under /assets/" if path.startswith("/assets/") else "moved off /assets/"


def url_matrix() -> Dict[str, Dict[str, Dict[str, str]]]:
    node = run_node([], [[b, u] for _, b, u in URL_FIXTURES]) if node_available() else None
    m: Dict[str, Dict[str, Dict[str, str]]] = {}
    for i, (label, b, u) in enumerate(URL_FIXTURES):
        row = {name: {"result": fn(b, u)} for name, fn in PY_URL.items()}
        if node:
            row["node new URL"] = {"result": node["urls"][i]}
        for v in row.values():
            v["where"] = url_where(v["result"])
        m[label] = row
    return m


def study(seed: int = 218, n: int = 2000) -> Dict[str, Any]:
    root = tempfile.mkdtemp(prefix="path-joiner-")
    try:
        base = make_tree(root)
        g = guard_study(make_names(n, seed), base)
    finally:
        shutil.rmtree(root)
    return {"joiners": joiner_matrix(), "guards": g, "urls": url_matrix(), "node": node_available(), "n": n}
