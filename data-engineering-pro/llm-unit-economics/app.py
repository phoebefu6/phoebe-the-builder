"""Streamlit: change the assumptions and watch which model is cheapest per COMPLETED task, not per token."""

from __future__ import annotations

import explore as E
import streamlit as st

st.set_page_config(page_title="LLM unit economics", layout="wide")
st.title("Token cost is not the cost")
st.caption("A fictional support workflow on four fictional model tiers. A task is done when a correct answer reaches "
           "the customer, by the model or by a person.")

c1, c2, c3, c4 = st.columns(4)
detect = c1.slider("Validator catches this share of wrong answers", 0.0, 1.0, E.ASSUMPTIONS["detect"], 0.01, key="detect")
retries = c2.slider("Retries on the same model", 0, 4, int(E.ASSUMPTIONS["retries"]), key="retries")
human = c3.number_input("$ a person costs per flagged task", 0.0, 100.0, E.ASSUMPTIONS["human_fix"], key="human")
escape = c4.number_input("$ a wrong answer costs once it reaches the customer", 0.0, 500.0, E.ASSUMPTIONS["escape"],
                         key="escape")
a = dict(E.ASSUMPTIONS, detect=detect, retries=retries, human_fix=human, escape=escape)
if detect == 0 and retries > 0:
    st.info("With a validator that catches nothing, retries never fire: every wrong answer goes straight to the customer.")

res = {n: E.simulate(c, n=5_000, a=a) for n, c in E.policies(a).items()}
best = min(res, key=lambda k: res[k]["total"])
tok = min(E.MODELS, key=E.list_price)
m1, m2 = st.columns(2)
m1.metric("Cheapest per token", tok)
m2.metric("Cheapest per completed task", best, f"${res[best]['total']:.3f} per task", delta_color="off")
rows = []
for n, r in res.items():
    rows.append({"policy": n, "$ per Mtok": round(E.list_price(n), 2) if n in E.MODELS else None,
                 "calls per task": round(r["calls"], 2), "tokens $": round(r["tokens"], 4),
                 "people $": round(r["human"], 4), "escapes $": round(r["escape"], 4),
                 "$ per completed task": round(r["total"], 4), "token share": f"{r['token_share']:.1%}",
                 "wrong answers reaching customers": f"{r['escaped']:.1%}"})
st.dataframe(rows, use_container_width=True, key="table")
st.caption("Simulated on 5,000 tasks; evidence.txt uses 20,000. Prices and accuracies are illustrative: edit MODELS and "
           "ACCURACY in explore.py to match your contract and your own eval set.")
