"""Streamlit: set a budget, judge the 21 queries or your own SQL before it runs, then see what it really read."""

from __future__ import annotations

import os
import shutil
import tempfile

import duckdb
import explore as E
import sqlglot
import streamlit as st

st.set_page_config(page_title="Query cost guard", layout="wide")
st.title("One query scanned four terabytes")
st.caption("Seven pre-flight guards judge each query from its text, its plan and the Parquet footers, before a data page "
           "is read. Then it runs through a filesystem that counts the bytes. Dollars are a model: a fictional table "
           "scaled to the size below, billed per TB read.")

c1, c2, c3 = st.columns(3)
budget = c1.number_input("Budget per query (USD)", 0.01, 1000.0, 2.0, key="budget")
tb = c2.number_input("Table size (TB)", 0.1, 10_000.0, 4.0, key="tb")
price = c3.number_input("USD per TB read", 0.1, 100.0, 5.0, key="price")
a = {**E.ASSUMPTIONS, "budget_usd": budget, "table_tb": tb, "usd_per_tb": price}


@st.cache_data(show_spinner="Judging, then running, 21 queries...")
def go(items: tuple) -> dict:
    return E.run(231, None, dict(items))


r = go(tuple(a.items()))
st.dataframe([{"query": n, "really cost": round(v["usd"], 2), "plan guard said": round(v["est"]["plan + footers"], 2),
               "peak rows": v["peak_rows"], "truth": "over budget" if v["over"] else "runaway join" if v["explodes"]
               else "harmless", **{g: "refuse" if v["refuse"][g] else "run" for g in E.GUARDS}}
              for n, v in r["q"].items()], use_container_width=True)
st.dataframe([{"guard": g, "over budget, let through": len(s["missed_over"]), "USD let through":
               round(s["let_through_usd"], 2), "runaway, let through": len(s["missed_explode"]),
               "harmless, refused": len(s["refused_ok"])} for g, s in E.score(r["q"]).items()], use_container_width=True)

st.subheader("Judge your own SQL")
st.caption("Tables: events(event_id, customer_id, event_ts, amount, status, payload, dt), customers(customer_id, "
           "segment), promo_days(dt). The query is planned, never run.")
sql = st.text_area("SQL", E.QUERIES["AND/OR without brackets"], key="sql")
if sql.strip():
    root = tempfile.mkdtemp()
    try:
        tree = sqlglot.parse(sql, read="duckdb")
        if len(tree) != 1 or not isinstance(tree[0], (sqlglot.exp.Select, sqlglot.exp.Union)):
            st.error("One SELECT statement only.")
        else:
            E.write_tables(root)
            j = E.judge(E.connect(root), sql, E.footers(root), a)
            st.metric("Plan + footers estimate", f"${j['est']['plan + footers']:.2f}",
                      "refuse" if j["refuse"]["plan + footers + keys"] else "run", delta_color="off")
            st.json(j)
    except (duckdb.Error, sqlglot.errors.SqlglotError) as e:
        st.error(f"Refused: it does not plan. {e}")
    finally:
        shutil.rmtree(root, ignore_errors=True)

if os.path.exists("query_cost_guard.png"):
    st.image("query_cost_guard.png")
