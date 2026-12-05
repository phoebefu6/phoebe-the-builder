"""Streamlit: type a glob pattern, see which files each of the 16 matchers returns on a small real tree."""

from __future__ import annotations

import os
import shutil
import tempfile

import explore as E
import streamlit as st

st.set_page_config(page_title="Glob semantics", layout="wide")
st.title("The wildcard matched too much")
st.caption("One pattern, 16 matchers (bash, zsh, Python glob/pathlib/fnmatch, pathspec, git) on a real temp tree. "
           "Every file name fictional; the tree is deleted after each run.")

tree_txt = st.text_area("Files in the tree (one relative path per line)", "\n".join(E.FIXED_TREE), height=220)
pattern = st.text_input("Pattern", "**/*.csv")

files = [ln.strip() for ln in tree_txt.splitlines() if ln.strip() and not ln.strip().startswith(("/", ".."))]
root = tempfile.mkdtemp(prefix="globapp_")
try:
    E.make_tree(root, files)
    res = E.run_all(root, [pattern])[pattern]
finally:
    shutil.rmtree(root)

rows = [{"matcher": m, "count": (None if isinstance(v, str) else len(v)),
         "files": v if isinstance(v, str) else ", ".join(sorted(v)) or "(nothing)"} for m, v in res.items()]
st.dataframe(rows, use_container_width=True)
answers = {E._key(v).__repr__() for v in res.values()}
st.info(f"{len(answers)} different answers from {len(res)} matchers for {pattern!r}.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (2,000-file seeded repo, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("glob_semantics.png"):
    st.image("glob_semantics.png")
