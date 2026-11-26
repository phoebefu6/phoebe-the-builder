"""Streamlit front end: type one awkward value, see what each CSV writer puts on disk and whether three readers
get it back.

Verified headless with `streamlit.testing.v1.AppTest`, widgets BY KEY.
"""

from __future__ import annotations

import explore as E
import streamlit as st

st.set_page_config(page_title="csv quote writer", layout="wide")
st.title("Our export broke their importer: one value, 9 CSV writers, 3 readers")
tab_try, tab_study = st.tabs(["Try a value", "The study"])

with tab_try:
    value = st.text_area("One note value (line breaks allowed)", 'customer said "call back, after 5pm"', key="value")
    if not value:
        st.warning("Empty value: every writer writes nothing for it, and most readers then give back null.")
    else:
        rows = E.check(value)
        st.table(rows)
        broken = [r["writer"] for r in rows if any(r[k] != "exact" for k in r if k not in ("writer",)
                                                   and not k.startswith("bytes"))]
        if broken:
            st.error(f"{len(broken)} of {len(rows)} writers produce a file at least one reader gets wrong: "
                     f"{', '.join(broken)}. Agree the dialect with the consumer, and test with THEIR reader.")
        else:
            st.success("Every writer's file reads back exactly in all three readers.")

with tab_study:
    st.image("quoting.png")
    st.code(open("evidence.txt").read())
