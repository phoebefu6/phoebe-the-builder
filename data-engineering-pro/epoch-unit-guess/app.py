"""Streamlit: type an epoch integer; see what every in-process reader and every guessing rule decides it means."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="Epoch unit guess", layout="wide")
st.title("The timestamp says 1970")
st.caption("One integer, no unit. The in-process readers and the eight guessing rules run live here; PostgreSQL "
           "and MySQL are in the committed evidence below (they need a server).")

raw = st.text_input("Epoch integer", "1796688000000").strip().replace(",", "").replace("_", "")
try:
    v = int(raw)
except ValueError:
    st.error("Type a whole number, for example 1796688000000.")
    st.stop()

st.subheader("What it would mean in each unit")
st.dataframe([{"if the writer used": u, "the instant is": E.show(v * E.NS[u], "") if abs(v * E.NS[u]) < 2.5e20
               else E.FAR} for u in E.UNITS], width="stretch")


def cell(fn):
    r = E.attempt(fn)
    if isinstance(r, Exception):
        return "error: " + str(r).splitlines()[0][:70]
    if r is None or r is E.NOT_CONVERTED:
        return "refused / null / left as a number"
    return E.show(r, r)


rules = [{"rule": r.name, "how it decides": r.note, "reads it as": cell(lambda r=r: r.read(v))} for r in E.rules()]
readers = [{"reader": r.name, "how it was called": r.note, "returns": cell(lambda r=r: E.to_ns(r.one(v)))}
           for r in E.in_process()]
answers = {x["reads it as"] for x in rules if x["reads it as"][:1].isdigit()}
st.metric("Different instants the guessing rules return for this one integer", len(answers))
st.subheader("Unit-guessing rules")
st.dataframe(rules, width="stretch")
st.subheader("Readers, default call with no unit")
st.dataframe(readers, width="stretch")
st.info("No rule can tell 1 January 1971 in ms from 1 January 2970 in s. Carry the unit in the column name or the "
        "schema (created_at_ms, timestamp[us]) and pass it explicitly; refuse a column whose values do not land "
        "in the range you expect.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (15 readers incl. PostgreSQL 16 and MySQL 5.7; sweep 1900-2200; 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("epoch_unit_guess.png"):
    st.image("epoch_unit_guess.png")
