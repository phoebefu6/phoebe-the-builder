"""Streamlit: enter before and after for three drivers and see every bridge side by side."""

from __future__ import annotations

import explore as E
import numpy as np
import pandas as pd
import streamlit as st

LABEL = {"one_at_a_time": "one at a time, others at before", "after_base": "one at a time, others at after",
         "rescaled": "one at a time, stretched to add up", "shapley": "average of all orders (Shapley)",
         "lmdi": "log-mean (LMDI)", "waterfall_low": "waterfall, lowest of 6 orders",
         "waterfall_high": "waterfall, highest of 6 orders"}
DEFAULT = {"visits": (100_000.0, 115_000.0), "conversion": (0.03, 0.0285), "order value": (60.0, 69.6)}

st.set_page_config(page_title="Which driver moved it?", layout="wide")
st.title("Which driver moved it?")
st.caption("Metric = visits x conversion x order value. One change, split between the drivers by every common "
           "bridge. A joint change has no true split, so the page shows where the bridges part.")

before, after = [], []
for col, (name, (b0, a0)) in zip(st.columns(3), DEFAULT.items()):
    fmt = "%.4f" if name == "conversion" else "%.2f"
    before.append(col.number_input(f"{name}, before", value=b0, format=fmt, key=f"b_{name}"))
    after.append(col.number_input(f"{name}, after", value=a0, format=fmt, key=f"a_{name}"))
limit = st.number_input("Left over you can accept, % of the change", 0.0, 100.0, 1.0, step=0.5, key="limit") / 100

t = E.bridge_table(before, after)
total = t["total"]
if total == 0:
    st.warning("The metric did not change, so there is nothing to split.")
    st.stop()
left = total - t["rows"]["one_at_a_time"].sum()
m1, m2, m3 = st.columns(3)
m1.metric("Change in the metric", f"{total:+,.0f}")
m2.metric("One-at-a-time bridge leaves over", f"{abs(left / total):.2%}")
m3.metric("Largest bar across the 6 waterfall orders", " or ".join(t["names"][i] for i in t["waterfall_tops"]))
if len(t["waterfall_tops"]) > 1:
    st.error("The waterfall names a different largest bar depending on the order of the bars. Report the average of "
             "all orders (Shapley), or state the order on the slide.")
elif abs(left / total) > limit:
    st.error(f"The one-at-a-time bridge leaves {abs(left / total):.2%} of the change unassigned, more than the "
             f"{limit:.2%} you accept. Use a bridge that adds up.")
else:
    st.success("Every waterfall order names the same largest bar and the one-at-a-time bridge is within your limit.")
if np.isnan(t["rows"]["lmdi"]).any():
    st.info("A driver is zero or negative, so the log-mean (LMDI) bridge has no answer here.")
rows = [{"bridge": LABEL[m], **{n: f"{v:+,.0f}" for n, v in zip(t["names"], r)},
         "bars add to": "" if m.startswith("waterfall") else f"{r.sum():+,.0f}"} for m, r in t["rows"].items()]
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
st.caption("Waterfall rows show the lowest and highest bar each driver gets over the six possible orders.")
