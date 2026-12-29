"""Every figure quoted in the README is in evidence.txt."""

from __future__ import annotations

import re


def test_readme_numbers_are_in_the_evidence() -> None:
    ev = open("evidence.txt").read()
    body = open("README.md").read().split("## The short version")[1].split("## Business Impact")[0]
    quoted = set(re.findall(r"[+-]?\d+\.\d+%|\d+ of \d+", body))
    assert len(quoted) > 25
    missing = sorted(q for q in quoted if q not in ev)
    assert not missing, missing
