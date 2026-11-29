"""Streamlit front end: paste a YAML config, see what every reader makes of it.

Verified headless with `streamlit.testing.v1.AppTest`, widgets BY KEY.
"""

from __future__ import annotations

import explore as E
import streamlit as st

DEFAULT = """defaults: &defaults
  timeout: 30
  db: {host: db.internal, port: 5432}
prod:
  <<: *defaults
  db: {host: db-prod.internal}
"""

st.set_page_config(page_title="yaml merge key", layout="wide")
st.title("The override did not apply: one YAML config, 13 readers")
tab_try, tab_study = st.tabs(["Try a config", "The study"])

with tab_try:
    text = st.text_area("A YAML document", DEFAULT, height=200, key="doc")
    if not text.strip():
        st.warning("Empty document: every reader returns null for it.")
    else:
        rows = E.check(text)
        st.table(rows)
        results = {r["result"] for r in rows}
        if len(results) > 1:
            st.error(f"The readers disagree: {len(results)} different results from {len(rows)} readers. "
                     "Pin the reader your service uses, and test the config with it.")
        else:
            st.success("Every reader returns the same thing for this document.")

with tab_study:
    st.image("merge_key.png")
    st.code(open("evidence.txt").read())
