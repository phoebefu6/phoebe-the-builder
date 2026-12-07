"""Streamlit: type a date string; see what every in-process reader decides it means, live."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Date parser ambiguity", layout="wide")
st.title("Which day is 03/04/2026?")
st.caption("One string, many readers. The in-process readers run live here; PostgreSQL and MySQL are in the "
           "committed evidence below (they need a server).")

s = st.text_input("Date string", "03/04/2026").strip()
if not s:
    st.error("Type a date string.")
    st.stop()

readings = E.PROBES.get(s)
rows = []
for e in E.in_process():
    r, _ = E.attempt(lambda: E.as_date(e.one(s)))
    out = E.classify(r, s) if readings is not None else ("error" if isinstance(r, Exception) else
                                                        "null" if r is None else "a date")
    rows.append({"reader": e.name, "decided": out, "returned": str(r).splitlines()[0][:90] if r is not None else "",
                 "how it was called": e.note})
dates = {x["returned"] for x in rows if x["decided"] not in ("error", "null")}
st.metric("Different dates returned for one string", len(dates))
st.dataframe(rows, use_container_width=True)
st.info("A reader that fills a missing day or year from today will give a different answer tomorrow. Write and "
        "read ISO 8601 (yyyy-mm-dd) with an explicit format; anything else is a guess.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (17 readers incl. PostgreSQL 16 and MySQL 5.7; 2,000 orders, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("date_parser_ambiguity.png"):
    st.image("date_parser_ambiguity.png")
