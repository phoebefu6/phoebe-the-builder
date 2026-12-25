"""Write evidence.txt and results.json. Every number in the README comes from here. Seeded; the shop is fictional and
every reader was run rather than modelled."""

from __future__ import annotations

import datetime as dt
import json
import platform
import sqlite3
from typing import Any, Dict, List, Tuple

import duckdb
import explore as E
import numpy as np
import pandas as pd
import polars as pl

START, END = dt.date(2024, 1, 1), dt.date(2027, 12, 31)
EDGE = [dt.date(2024, 12, 30), dt.date(2026, 12, 27), dt.date(2026, 12, 28), dt.date(2027, 1, 1), dt.date(2027, 1, 3),
        dt.date(2027, 1, 4)]
SEEDS = 200
NOISE = 0.10
ROLLUPS = [("start", 0), ("end", 0), ("middle", 0), ("start", 6), ("end", 6), ("middle", 6)]
RULE = {"start": "first day", "end": "last day", "middle": "fourth day"}
FIRST = {0: "Monday", 6: "Sunday", 5: "Saturday"}


def section_edge(dates: List[dt.date], labels: Dict[str, List[str]]) -> List[str]:
    idx = [dates.index(d) for d in EDGE]
    out = [f"{'':42s} " + " ".join(f"{d.strftime('%a %d %b %y'):>13s}" for d in EDGE)]
    out += [f"{name:42s} " + " ".join(f"{labels[k][i]:>13s}" for i in idx) for k, name in E.READERS.items()]
    out.append(f"{'different names for the day':42s} "
               + " ".join(f"{len({labels[k][i] for k in E.READERS}):13d}" for i in idx))
    return out


def section_groupings(dates: List[dt.date], labels: Dict[str, List[str]]) -> Tuple[List[str], Dict[str, Any]]:
    res = {k: E.audit(dates, labels[k]) for k in E.READERS}
    out = [f"{'':42s} {'weeks':>5s} {'under 7':>8s} {'over 7':>7s} {'split':>6s} {'days not in a whole week of':>30s}",
           f"{'':42s} {'':5s} {'days':>8s} {'days':>7s} {'':6s} {'Monday':>15s} {'Sunday':>14s}"]
    for k, name in E.READERS.items():
        r = res[k]
        out.append(f"{name:42s} {r['buckets']:5d} {r['short']:8d} {r['long']:7d} {r['split']:6d} "
                   f"{r['days_off_monday']:15d} {r['days_off_sunday']:14d}")
    parts = {tuple(sorted(tuple(v) for v in E.groups(labels[k]).values())) for k in E.READERS}
    out.append(f"different groupings of the same {len(dates)} days: {len(parts)}; "
               f"different label sets: {len({tuple(labels[k]) for k in E.READERS})}")
    long_ = [lab for lab, v in E.groups(labels["duck_year_week"]).items() if len(v) > 7]
    for lab in long_:
        days = [dates[i] for i in E.groups(labels["duck_year_week"])[lab]]
        out.append(f"year(d), week(d) bucket {lab}: {len(days)} days, {days[0]} to {days[-1]}, "
                   f"{(days[-1] - days[0]).days + 1} days apart end to end")
    return out, res


def section_weekday(dates: List[dt.date]) -> List[str]:
    sun = dt.date(2026, 12, 27)
    nums = E.weekday_numbers(sun)
    week = [sun - dt.timedelta(days=6 - i) for i in range(7)]  # Monday 21 Dec to Sunday 27 Dec
    per_day = [E.weekday_numbers(d) for d in week]
    total = sum(E.PROFILE)
    out = [f"{'':28s} {'Sunday is':>9s}   days kept by the filter 'day number >= 5'   share of a week's revenue"]
    for name in E.WEEKDAY_READERS:
        kept = [i for i in range(7) if per_day[i][name] >= 5]
        out.append(f"{name:28s} {nums[name]:9d}   {' '.join(E.DAYS[i] for i in kept):41s} "
                   f"{sum(E.PROFILE[i] for i in kept) / total:8.1%}")
    return out


def section_year_end(dates: List[dt.date], labels: Dict[str, List[str]], s: pd.Series) -> List[str]:
    out = [f"flat fictional shop: every whole week sells exactly {sum(E.PROFILE) * E.BASE:,.0f}"]
    full = sum(E.PROFILE) * E.BASE
    for k in ("python_U", "sqlite_W", "duck_year_week", "duck_trunc"):
        g = E.groups(labels[k])
        keys = [lab for lab in g if dates[g[lab][0]] >= dt.date(2026, 12, 14) and dates[g[lab][0]] <= dt.date(2027, 1, 10)]
        row = ", ".join(f"{lab} {len(g[lab])}d {s.iloc[g[lab]].sum() / full - 1:+.0%}" for lab in keys)
        out.append(f"{E.READERS[k]:34s} {row}")
    g = E.groups(labels["duck_year_week"])
    order = sorted(g)
    lab = "2027-W53"
    out.append(f"sorted by its own label, {lab} ({len(g[lab])} days of January 2027) is row {order.index(lab) + 1} of "
               f"{len(order)}, after {order[order.index(lab) - 1]}")
    return out


def section_long_year(dates: List[dt.date], s: pd.Series) -> List[str]:
    iso = pd.Series(s.index.isocalendar().year.to_numpy(), index=s.index)
    wide = E.date_range(dt.date(2023, 12, 25), dt.date(2028, 1, 9))
    sw = E.shop(wide)
    isow = sw.index.isocalendar()
    by_iso = sw.groupby(isow.year.to_numpy()).agg(["count", "sum"]).loc[2024:2027]
    by_cal = s.groupby(s.index.year).agg(["count", "sum"])
    out = [f"{'year':6s} {'calendar days':>13s} {'growth':>8s} {'ISO-week-year days':>19s} {'weeks':>6s} {'growth':>8s}"]
    for y in range(2024, 2028):
        cg = "" if y == 2024 else f"{by_cal.loc[y, 'sum'] / by_cal.loc[y - 1, 'sum'] - 1:+.2%}"
        ig = "" if y == 2024 else f"{by_iso.loc[y, 'sum'] / by_iso.loc[y - 1, 'sum'] - 1:+.2%}"
        out.append(f"{y:<6d} {by_cal.loc[y, 'count']:13d} {cg:>8s} {by_iso.loc[y, 'count']:19d} "
                   f"{by_iso.loc[y, 'count'] // 7:6d} {ig:>8s}")
    wk = pd.DataFrame({"y": isow.year.to_numpy(), "w": isow.week.to_numpy(), "v": sw.to_numpy()})
    wk = wk.groupby(["y", "w"], as_index=False)["v"].sum()
    wk = wk[wk.y.between(2025, 2027)]
    prev = wk.assign(y=wk.y + 1).rename(columns={"v": "last_year"})
    j = wk[wk.y.between(2026, 2027)].merge(prev, on=["y", "w"], how="left")
    miss = j[j.last_year.isna()]
    out.append(f"'same week number last year' join, ISO weeks 2026-2027: {len(j)} weeks, {len(miss)} with no match "
               f"({', '.join(f'{int(r.y)}-W{int(r.w):02d}' for r in miss.itertuples())})")
    out.append(f"days moved between years by using the ISO week-year instead of the calendar year: "
               f"{int((iso.to_numpy() != s.index.year).sum())} of {len(s)}")
    return out


def section_months(s: pd.Series) -> Tuple[List[str], Dict[str, Any]]:
    truth = E.monthly(s)
    out = [f"{'weekly totals filed under the month of':40s} {'mean gap':>9s} {'lowest':>8s} {'highest':>8s} "
           f"{'months with 5 weeks':>20s} {'opposite direction':>18s}"]
    res: Dict[str, Any] = {"months": [str(m) for m in truth.index], "truth": truth.round(2).tolist()}
    for rule, first in ROLLUPS:
        m = E.monthly(s, rule, first).reindex(truth.index).fillna(0.0)
        gap = m / truth - 1
        w = E.weekly(s, first, whole_only=False)
        per = w.groupby((w.index + pd.Timedelta(days={"start": 0, "end": 6, "middle": 3}[rule])).to_period("M")).count()
        differs = int((np.sign(m.diff().round(6)) * np.sign(truth.diff().round(6)) < 0).sum())
        name = f"the week's {RULE[rule]}, {FIRST[first]} weeks"
        out.append(f"{name:40s} {gap.abs().mean():9.2%} {gap.min():+8.2%} {gap.max():+8.2%} "
                   f"{int((per.reindex(truth.index) == 5).sum()):14d} of {len(truth)} {differs:12d} of {len(truth) - 1}")
        res[f"{rule}_{first}"] = m.round(2).tolist()
    mom = truth.pct_change().dropna()
    wk = E.monthly(s, "start", 0).reindex(truth.index).pct_change().dropna()
    out.append(f"month-over-month change of a shop that never changes: by day {mom.min():+.2%} to {mom.max():+.2%}, "
               f"from weekly totals {wk.min():+.2%} to {wk.max():+.2%}")
    return out, res


def section_overnight(s: pd.Series) -> List[str]:
    out = [f"{'rule':24s} {'months that moved':>18s} {'mean move':>10s} {'largest':>9s}"]
    for rule in ("start", "end", "middle"):
        a, b = E.monthly(s, rule, 0), E.monthly(s, rule, 6)
        idx = E.monthly(s).index
        move = (b.reindex(idx) / a.reindex(idx) - 1).abs()
        out.append(f"week's {RULE[rule]:17s} {int((move > 1e-9).sum()):11d} of {len(idx)} {move[move > 1e-9].mean():10.2%} "
                   f"{move.max():9.2%}")
    a, b = E.monthly(s, "by_day"), E.monthly(s, "by_day")
    out.append(f"totals by day: {int(((a - b).abs() > 1e-9).sum())} of {len(a)} moved (the week setting is not used)")
    return out


def section_week_start(dates: List[dt.date]) -> Tuple[List[str], Dict[str, Any]]:
    flips = {5: [], 6: []}
    big = {5: [], 6: []}
    best = {5: 0, 6: 0}
    for seed in range(SEEDS):
        s = E.shop(dates, np.random.default_rng(seed), NOISE)
        mon = E.weekly(s, 0).pct_change().dropna()
        y26 = s[(s.index >= "2026-01-03") & (s.index <= "2026-12-20")]
        for first in (5, 6):
            # the Sunday (Saturday) week that shares six (five) days with a Monday week starts 1 (2) days earlier
            oth = E.weekly(s, first).pct_change().dropna()
            oth.index = oth.index + pd.Timedelta(days=7 - first)
            both = pd.concat([mon, oth], axis=1, join="inner").to_numpy()
            diff = np.sign(both[:, 0]) != np.sign(both[:, 1])
            flips[first].append(diff.mean())
            big[first].append(diff[np.abs(both[:, 0]) > 0.05].mean())
            bm, bo = E.weekly(y26, 0).idxmax(), E.weekly(y26, first).idxmax()
            best[first] += int(abs((bo - bm).days) > 3)
    out = [f"{SEEDS} fictional shops, {NOISE:.0%} daily noise, no trend; week-over-week change against Monday weeks"]
    for first in (6, 5):
        out.append(f"{FIRST[first] + ' weeks':16s} direction differs in {np.mean(flips[first]):6.1%} of weeks; "
                   f"{np.mean(big[first]):6.1%} where the Monday move is above 5%; "
                   f"best week of 2026 is a different week in {best[first] / SEEDS:6.1%} of shops")
    s = E.shop(dates)
    promo = s.copy()
    promo[pd.Timestamp("2026-06-13")] *= 2
    promo[pd.Timestamp("2026-06-14")] *= 2
    lift = {}
    for first in (0, 6):
        lift[first] = (E.weekly(promo, first) / E.weekly(s, first) - 1)
        lift[first] = lift[first][lift[first] > 1e-9]
        out.append(f"one promotion weekend (Sat 13 and Sun 14 June 2026, sales doubled), {FIRST[first]} weeks: "
                   + ", ".join(f"week of {k.date()} {v:+.1%}" for k, v in lift[first].items()))
    return out, {"flip": {FIRST[k]: float(np.mean(v)) for k, v in flips.items()},
                 "promo": {FIRST[k]: [float(x) for x in v] for k, v in lift.items()}}


def section_join(dates: List[dt.date], labels: Dict[str, List[str]]) -> List[str]:
    a, b = set(labels["pandas_resample"]), set(labels["duck_trunc"])
    out = [f"pandas resample('W') labels joined to DuckDB date_trunc('week') labels: {len(a & b)} of {len(a)} weeks match "
           f"(same {len(a)} groups; one is named by its Sunday end, the other by its Monday start)"]
    months = sum(1 for x, y in zip(sorted(a), sorted(b)) if x[:7] != y[:7])
    out.append(f"weeks whose two labels fall in different months: {months} of {len(a)}")
    a, b = E.groups(labels["duck_year_week"]), E.groups(labels["duck_yearweek"])
    shared = set(a) & set(b)
    out.append(f"DuckDB year(d), week(d) joined to yearweek(d): {len(shared)} of {len(b)} labels match, and "
               f"{sum(1 for k in shared if a[k] != b[k])} of those hold different days")
    return out


def build() -> Tuple[str, Dict[str, Any]]:
    dates = E.date_range(START, END)
    labels = E.week_labels(dates)
    s = E.shop(dates)
    grp, audit = section_groupings(dates, labels)
    mon, months = section_months(s)
    wst, ws = section_week_start(dates)
    sections = [
        ("Six days at the turn of two years: what each reader calls the week", section_edge(dates, labels)),
        (f"{len(dates)} days ({START} to {END}) as groups: which days end up together", grp),
        ("The day number of a Sunday, and a weekend filter built on it", section_weekday(dates)),
        ("A weekly chart of a shop that never changes, around New Year 2027", section_year_end(dates, labels, s)),
        ("The year with 53 weeks", section_long_year(dates, s)),
        ("Month totals built from a weekly table, against the totals by day", mon),
        ("The month totals moved overnight: the week start changed from Monday to Sunday", section_overnight(s)),
        ("Does the week start change the story?", wst),
        ("Joining two weekly tables on the week label", section_join(dates, labels)),
    ]
    env = (f"python {platform.python_version()}, duckdb {duckdb.__version__}, sqlite {sqlite3.sqlite_version}, pandas "
           f"{pd.__version__}, polars {pl.__version__}, numpy {np.__version__}")
    text = "date-bucketing evidence (seeded; fictional shop, real engines)\n" + env + "\n"
    for i, (title, lines) in enumerate(sections, 1):
        text += f"\n{i}. {title}\n" + "\n".join(lines) + "\n"
    return text, {"audit": audit, "months": months, "week_start": ws}


def main() -> None:
    text, res = build()
    open("evidence.txt", "w").write(text)
    json.dump(res, open("results.json", "w"), indent=1)
    print(text)


if __name__ == "__main__":
    main()
