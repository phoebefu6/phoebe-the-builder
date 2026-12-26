"""Streamlit: type last year's and this year's number and see what every convention and every real reader prints."""

from __future__ import annotations

import explore as E
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Growth is infinite", layout="wide")
st.title("Growth is infinite")
st.caption("One change, six conventions and seven real readers. Then a fictional portfolio scored against the "
           "direction profit really moved.")

c1, c2 = st.columns(2)
old = c1.number_input("Last year", value=-20.0, step=1.0, key="old")
new = c2.number_input("This year", value=-10.0, step=1.0, key="new")
conv = {k: E.show(float(E.convention(k, [old], [new])[0])) for k in E.CONVENTIONS}
read = {k: E.show(v) for k, v in E.read_pair(old, new).items()}
answers = set(conv.values()) | (set(read.values()) - {"not whole numbers"})
direction = "rose" if new > old else "fell" if new < old else "did not move"
classic = float(E.convention("classic", [old], [new])[0])
m1, m2, m3 = st.columns(3)
m1.metric("Different answers", len(answers))
m2.metric("The number really", direction)
m3.metric("The usual formula prints", conv["classic"])
if old < 0 and new != old:
    st.error(f"The base is negative, so (new - old) / old has the wrong sign: the number {direction} and the report "
             f"prints {conv['classic']}.")
elif old == 0:
    st.error("The base is zero. Depending on the tool this row is infinite, blank, an error, or silently dropped "
             "from every average and filter.")
elif np.sign(classic) == np.sign(new - old):
    st.success("Positive base: every convention except midpoint prints the same figure.")
left, right = st.columns(2)
left.subheader("Six conventions")
left.dataframe(pd.DataFrame({"convention": list(conv), "formula": [E.CONVENTIONS[k] for k in conv],
                             "prints": list(conv.values())}), hide_index=True, width="stretch")
right.subheader("Seven real readers")
right.dataframe(pd.DataFrame({"reader": [E.READERS[k] for k in read], "returns": list(read.values())}),
                hide_index=True, width="stretch")

st.subheader("A fictional portfolio")
c3, c4 = st.columns(2)
seed = int(c3.number_input("Seed", 0, 999, 7, key="seed"))
lines = int(c4.number_input("Product lines", 50, 2000, 300, step=50, key="lines"))
p = E.portfolio(seed, lines)
rows = [{"convention": k, **E.verdicts(E.convention(k, p["old"], p["new"]), p["old"], p["new"])} for k in E.CONVENTIONS]
score = pd.DataFrame(rows).rename(columns={"right": "right way", "wrong_way": "wrong way", "says_flat": "says 0%"})
st.metric("Lines where the usual formula points the wrong way", int(score.loc[0, "wrong way"]))
st.caption("The lines are invented. 'Wrong way' means the growth figure has the opposite sign to the change in profit.")
st.dataframe(score, hide_index=True, width="stretch")
