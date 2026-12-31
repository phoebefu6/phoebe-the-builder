"""Streamlit: monthly sales in, and what every seasonal reader says about the newest month."""

from __future__ import annotations

import explore as E
import numpy as np
import pandas as pd
import streamlit as st

LABEL = {"raw_mom": "month on month, not adjusted", "yoy": "year on year",
         "average": "month averages + straight trend", "classical": "classical (12-month average)", "stl": "STL",
         "stl_robust": "STL, robust", "stl_calendar": "STL after a weekday correction",
         "stl_3m": "same, last 3 months against 3 before (per month)"}


@st.cache_data
def sample(shop: int = 50) -> pd.DataFrame:
    y = E.make_shops()["log_sales"][shop]
    return pd.DataFrame({"month": pd.period_range(E.START, periods=len(y), freq="M").astype(str), "sales": np.exp(y).round(1)})


st.set_page_config(page_title="Is this growth, or is it December?", layout="wide")
st.title("Is this growth, or is it December?")
st.caption("Monthly totals in. Every common seasonal adjustment reads the newest month. The sample is fictional.")
up = st.file_uploader("CSV with two columns: month (YYYY-MM) and sales, oldest first", type="csv")
try:
    data = pd.read_csv(up) if up else sample()
    months = pd.PeriodIndex(data["month"].astype(str), freq="M")
except (KeyError, ValueError) as err:
    st.error(f"Could not read the file: {err}")
    st.stop()
last = st.slider("Close the books at month number", 25, max(26, len(data)), len(data), key="last")
data, months = data.iloc[:last], months[:last]
if not (np.diff(months.asi8) == 1).all():
    st.error("Months must be in order with none missing.")
    st.stop()
try:
    frame, says = E.read_series(data["sales"].to_numpy(), str(months[0]))
except ValueError as err:
    st.error(str(err))
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric(f"{months[-1]}: unadjusted, on last month", f"{says['raw_mom']:+.2%}")
c2.metric("Year on year", f"{says['yoy']:+.2%}")
c3.metric("Adjusted, 3 months against 3 before", f"{says['stl_3m']:+.2%} a month")
adjusted = [says[k] for k in ("average", "classical", "stl", "stl_robust", "stl_calendar")]
if min(adjusted) < 0 < max(adjusted):
    st.warning(f"The adjusted readers disagree on direction: {min(adjusted):+.2%} to {max(adjusted):+.2%}. One month cannot "
               "settle it. Use the three-month reading.")
else:
    st.info(f"All five adjusted readers agree on direction: {min(adjusted):+.2%} to {max(adjusted):+.2%}. The size still differs.")
if last < 60:
    st.info("Under five years of history, STL passes less than half of anything new in the newest month.")
st.line_chart(frame[["sales", "stl_calendar"]].rename(columns={"stl_calendar": "adjusted (STL after a weekday correction)"}),
              color=["#c3c9f7", "#5b4bb7"])
st.dataframe(pd.DataFrame([{"reader": LABEL[k], "newest month says": f"{v:+.2%}"} for k, v in says.items()]),
             hide_index=True, width="stretch")
st.caption("The weekday correction assumes the sample's weekday shares (DAY_WEIGHT in explore.py). Set your own there. "
           "Adjusted history is redrawn as months arrive, and a campaign repeated every year disappears into the season.")
