"""Streamlit: type an upload name, see where every joiner sends it and which guard lets it through."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Path joiner", layout="wide")
st.title("The path escaped the directory")
st.caption("One name, ten joiners, six guards. Every value fictional; nothing is read or written outside a temp dir.")

base = st.text_input("Base folder", E.BASE)
name = st.text_input("Upload name", "../uploads-old/secret.txt")

rows = []
for j, fn in E.PY_JOINERS.items():
    try:
        res = fn(base, name)
    except Exception as e:  # noqa: BLE001
        res = None
        st.caption(f"{j} raised {type(e).__name__}")
    rows.append({"joiner": j, "result": res, "lands": E.where(j, res, base)})
if E.node_available():
    out = E.run_node([[base, name]], [])["paths"][0]
    rows += [{"joiner": j, "result": r, "lands": E.where(j, r, base)} for j, r in out.items()]
st.subheader("Joiners")
st.dataframe(rows, use_container_width=True)

st.subheader("Guards (string-only: no file system is touched for this table)")
guards = []
for g, fn in E.GUARDS.items():
    try:
        ok = fn(base, name)
    except Exception as e:  # noqa: BLE001 - e.g. commonpath on mixed absolute/relative
        ok = f"raised {type(e).__name__}"
    guards.append({"guard": g, "accepts": ok})
st.dataframe(guards, use_container_width=True)
st.info("Only resolve().is_relative_to follows symlinks. A string check cannot see that base/shared points "
        "outside the folder.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (2,000 seeded names, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("path_joiner.png"):
    st.image("path_joiner.png")
