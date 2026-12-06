"""Streamlit: pick a value, a target type and an operation; see what every in-process tool returns, live."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Integer overflow across tools", layout="wide")
st.title("The count went negative")
st.caption("One value, one integer type, many tools. The in-process tools run live here; PostgreSQL and MySQL are "
           "in the committed evidence below (they need a server).")

c1, c2, c3 = st.columns(3)
raw = c1.text_input("Value", "2147483648")
ty = c2.selectbox("Target type", list(E.TYPES))
op = c3.selectbox("Operation", ["store", "add one", "sum of three copies", "running total of three copies"])

try:
    v = float(raw) if any(ch in raw.lower() for ch in ".en") else int(raw)
except ValueError:
    st.error(f"Not a number: {raw!r}")
    st.stop()

kind = {"store": "fstore" if isinstance(v, float) else "store", "add one": "add", "sum of three copies": "sum",
        "running total of three copies": "cumsum"}[op]
if kind in ("add", "sum", "cumsum") and isinstance(v, float):
    st.error("Add, sum and running total take an integer value.")
    st.stop()
arg = [v] * 3 if kind in ("sum", "cumsum") else v
lo, hi = E.bounds(ty)
if kind in ("add", "sum", "cumsum") and not lo <= v <= hi:
    st.error(f"Start from a value that fits {ty} ({lo:,} to {hi:,}); the operation is what overflows.")
    st.stop()

engs = [E.PyInt(), E.CTypes(), E.Struct(), E.Numpy(), E.Pandas(), E.Pandas(nullable=True), E.Arrow(),
        E.Arrow(checked=True), E.Polars(), E.Polars(strict=False), E.SQLite(), E.DuckDB()]
if E.NODE:
    engs.append(E.Node())
rows = []
for e in engs:
    p = E.probe(e, kind, ty, arg)
    rows.append({"tool": e.name, "outcome": p["outcome"], "warned": "yes" if p["warned"] else "",
                 "returned": "" if p["raw"] is None else str(p["raw"])})
st.metric("The true answer", f"{E.truth(kind, arg):,}" if E.truth(kind, arg) is not None else "no integer (NaN)")
st.dataframe(rows, use_container_width=True)
st.info("wrap = the bits were kept and the sign can flip; saturate = clamped to the type's limit; both come back "
        "with no error. Only an error, or a wider type, protects the number.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (16 tools incl. PostgreSQL 16 and MySQL 5.7; 300 sites, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("int_overflow_cast.png"):
    st.image("int_overflow_cast.png")
