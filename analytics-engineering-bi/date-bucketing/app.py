"""Streamlit: pick a date and see what every reader calls its week, then roll a fictional shop's weeks up to months."""

from __future__ import annotations

import datetime as dt

import explore as E
import pandas as pd
import streamlit as st

st.set_page_config(page_title="The month totals moved overnight", layout="wide")
st.title("The month totals moved overnight")
st.caption("One date, fifteen real readers of 'the week'. Then one fictional shop, rolled up from weeks to months.")

day = st.date_input("A date", dt.date(2027, 1, 1), min_value=dt.date(1971, 1, 1), max_value=dt.date(2199, 12, 1), key="day")
dates = E.date_range(day - dt.timedelta(days=10), day + dt.timedelta(days=10))
labels = E.week_labels(dates)
i = dates.index(day)
rows = []
for k, name in E.READERS.items():
    together = [dates[j] for j in E.groups(labels[k])[labels[k][i]]]
    rows.append({"reader": name, "calls the week": labels[k][i], "first day in it": together[0].strftime("%a %d %b %Y"),
                 "last day in it": together[-1].strftime("%a %d %b %Y"), "days": len(together)})
table = pd.DataFrame(rows)
names = table["calls the week"].nunique()
short = int((table["days"] < 7).sum())
m1, m2, m3 = st.columns(3)
m1.metric("Different names", names)
m2.metric("Readers with a short week", short)
m3.metric("Day number of this date", " / ".join(str(v) for v in sorted(set(E.weekday_numbers(day).values()))))
if short:
    st.error(f"{short} of {len(table)} readers cut this week short at the year boundary. A weekly chart will show a "
             "drop here that did not happen.")
else:
    st.success("Every reader gives this date a whole seven-day week. The names still differ.")
st.dataframe(table, hide_index=True, width="stretch")

st.subheader("Months built from a weekly table")
c1, c2, c3 = st.columns(3)
year = int(c1.number_input("Year", 2000, 2100, 2026, key="year"))
rule = c2.selectbox("File each week under the month of its", ["start", "middle", "end"], key="rule",
                    format_func=lambda r: {"start": "first day", "middle": "fourth day", "end": "last day"}[r])
first = c3.selectbox("Week starts on", [0, 6, 5], key="first", format_func=lambda f: {0: "Monday", 6: "Sunday", 5: "Saturday"}[f])
shop = E.shop(E.date_range(dt.date(year - 1, 12, 1), dt.date(year + 1, 1, 31)))
truth = E.monthly(shop)
truth = truth[truth.index.year == year]
rolled = E.monthly(shop, rule, first).reindex(truth.index)
gap = rolled / truth - 1
st.caption("The shop is fictional and sells the same amount every week, so every gap below comes from the calendar.")
st.metric("Largest gap to the totals by day", f"{gap.abs().max():.1%}")
st.dataframe(pd.DataFrame({"month": truth.index.astype(str), "total by day": truth.round(0).to_numpy(),
                           "from weekly table": rolled.round(0).to_numpy(), "gap %": (gap * 100).round(1).to_numpy()}),
             hide_index=True, width="stretch")
