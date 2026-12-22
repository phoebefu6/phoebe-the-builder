"""Streamlit: generate a fictional month, ask for 'the top N', and see who is in on merit and who is in by row order."""

from __future__ import annotations

import explore as E
import pandas as pd
import streamlit as st

st.set_page_config(page_title="The top 10 has 12 rows", layout="wide")
st.title("The top 10 has 12 rows")
st.caption("A fictional sales team. Rank by a coarse metric and 'the top N' has a tie at the cut: LIMIT picks among the "
           "tied reps by row order, RANK returns them all, DENSE_RANK returns far more.")

c1, c2, c3 = st.columns(3)
n = int(c1.number_input("Top N", 1, 50, E.TOP, key="n"))
grain = c2.selectbox("Rank by", ["deals (count)", "revenue rounded to $1k", "revenue to the cent"], key="grain")
seed = int(c3.number_input("Month (seed)", 0, 10_000, 0, key="seed"))

df = E.make_month(seed)
col = {"deals (count)": df.deals, "revenue rounded to $1k": (df.revenue / 1000).round(), "revenue to the cent": df.revenue}
board = pd.DataFrame({"rep_id": df.rep_id, "v": col[grain]})
s = E.split_board(board, n, "v")
b = E.boundary(board, n, "v")

m1, m2, m3 = st.columns(3)
m1.metric("In on merit", len(s["in"]))
m2.metric("Tied at the cut", len(s["row_order"]))
m3.metric("Seats left for them", b["seats"] if s["row_order"] else 0)
if s["row_order"]:
    st.error(f"{len(s['row_order'])} reps share {n}th place ({b['value']:g}) for {b['seats']} seat(s). Which of them a "
             f"LIMIT query pays depends on row order. Decide the rule: pay all {b['above'] + b['tied']} (RANK), or add a "
             "tiebreak you can defend (a second metric, earliest to reach it).")
else:
    st.success(f"No tie splits {n}th place: every reader returns the same {len(s['in'])} reps.")

rows = []
for k, name in E.METHODS.items():
    ids = E.top_n(board.rename(columns={"v": "deals"}), k, n)
    rows.append({"reader": name.replace("10", str(n)), "rows": len(ids),
                 "tied reps included": len(set(ids) & set(s["row_order"]))})
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
st.caption("Fictional data; every answer above is what DuckDB, SQLite or pandas returned on this table.")
