"""Streamlit: write one CREATE TABLE and one SELECT, see what SQLite and DuckDB store and return (in-process),
plus the committed evidence for PostgreSQL and MySQL."""

from __future__ import annotations

import os

import explore as E
import streamlit as st

st.set_page_config(page_title="SQL identifier quoting", layout="wide")
st.title("The column name broke the query")
st.caption("One DDL, several engines. SQLite and DuckDB run live in memory here; PostgreSQL and MySQL results are "
           "in the evidence below (they need a server). Every name fictional.")

ddl = st.text_input("CREATE TABLE (use double quotes)", 'CREATE TABLE Orders ("OrderID" int, Amount int)')
sel = st.text_input("SELECT", "SELECT orderid, amount FROM orders")

rows = []
for eng in (E.SQLite(), E.DuckDB()):
    _, err = E.attempt(eng, ddl)
    if err:
        rows.append({"engine": eng.name, "stored columns": "", "result header": "", "outcome": f"CREATE refused: {err}"})
        continue
    stored = ", ".join(eng.columns(eng.tables()[0]))
    _, err = E.attempt(eng, sel)
    head = "" if err else ", ".join(eng.describe(sel))
    rows.append({"engine": eng.name, "stored columns": stored, "result header": head, "outcome": err or "ok"})
st.dataframe(rows, use_container_width=True)
st.info("PostgreSQL folds unquoted names to lower case and matches quoted names exactly; SQLite, DuckDB and MySQL "
        "columns match case-insensitively even when quoted.")

if os.path.exists("evidence.txt"):
    with st.expander("Full evidence (PostgreSQL 16, MySQL 5.7 x2, SQLite, DuckDB; 300 tables, 30 seeds)"):
        st.code(open("evidence.txt").read())
if os.path.exists("sql_identifier_quoting.png"):
    st.image("sql_identifier_quoting.png")
