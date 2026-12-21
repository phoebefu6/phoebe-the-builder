"""Streamlit: plant a break or a mix shift in a fictional shop and see what the recommended scan says."""

from __future__ import annotations

import explore as E
import numpy as np
import streamlit as st

st.set_page_config(page_title="Which segment moved the metric?", layout="wide")
st.title("Which segment moved the metric?")
st.caption("A fictional shop, two weeks of traffic. Answer the mix question first, then look for a segment, "
           "and only believe a segment the multiplicity correction keeps.")

c1, c2, c3 = st.columns(3)
drop = c1.slider("Drop for Android users in Germany", 0.0, 0.6, E.PLANT_DROP, 0.05, key="drop")
paid = c2.slider("Paid social share of week-2 traffic", 0.05, 0.5, 0.18, 0.01, key="paid")
seed = int(c3.number_input("Seed", 0, 10_000, E.SEED, key="seed"))

rng = np.random.default_rng(seed)
s0, r0 = E.cell_shares(), E.cell_rates()
ps = np.array([c[2] == "paid_social" for c in E.CELLS])
s1 = np.where(ps, s0 * paid / s0[ps].sum(), s0 * (1 - paid) / s0[~ps].sum())
r1 = np.where(E.PLANTED_CELLS, r0 * (1 - drop), r0)
v0, v1 = rng.multinomial(E.N_VISITS, s0), rng.multinomial(E.N_VISITS, s1 / s1.sum())
res = E.culprit(v0, rng.binomial(v0, r0), v1, rng.binomial(v1, r1))
d = res["decomp"]

m1, m2, m3 = st.columns(3)
m1.metric("Change in conversion", f"{d['total'] * 100:+.3f} pp")
m2.metric("of which rate", f"{d['rate'] * 100:+.3f} pp")
m3.metric("of which traffic mix", f"{d['mix'] * 100:+.3f} pp")
if res["verdict"] is None:
    st.success("Nothing moved beyond noise: no slice survives the Benjamini-Hochberg correction across "
               f"{len(E.SLICES)} slices.", icon=None)
elif res["verdict"] == "mix":
    st.warning(f"The traffic mix moved the metric, not a segment. {res['flagged']} slices look significant, "
               "but their rates moved because their channel mix did.")
else:
    st.error(f"{res['slice']}: {res['pct']:+.1%} conversion, {res['share']:.1%} of traffic, p = {res['p']:.1e} "
             f"({res['flagged']} slice(s) flagged).")
st.caption("Fictional data. Replace draw() in explore.py with your own visits and conversions per cell.")
