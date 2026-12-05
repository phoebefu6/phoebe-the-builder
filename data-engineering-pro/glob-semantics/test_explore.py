"""The findings the README states, asserted against the engine on a real temp tree."""

from __future__ import annotations

import json
import os

import explore as E
import pytest


@pytest.fixture(scope="module")
def fx() -> dict:
    return E.fixed_probe()["results"]


def test_bash_32_has_no_globstar(fx: dict) -> None:
    assert fx["**/*.csv"]["bash 3.2"] == {"build/out.csv", "data/sales.csv", "data/[2026].csv"}
    assert fx["**/*.csv"]["bash 3.2"] == fx["**/*.csv"]["glob.glob"]


def test_fnmatch_star_crosses_slashes(fx: dict) -> None:
    assert "data/archive/2025/q4.csv" in fx["data/*.csv"]["fnmatch"]
    assert fx["data/*.csv"]["fnmatch"] == fx["data/*.csv"]["git ls-files"]
    assert "data/archive/old.csv" not in fx["data/*.csv"]["git :(glob)"]


def test_recursive_glob_misses_hidden_but_pathlib_does_not(fx: dict) -> None:
    assert "data/.draft.csv" not in fx["**/*.csv"]["glob recursive"]
    assert "data/.draft.csv" in fx["**/*.csv"]["pathlib.glob"]


def test_pathlib_double_star_alone_returns_no_files(fx: dict) -> None:
    assert fx["data/**"]["pathlib.glob"] == set()
    assert len(fx["data/**"]["glob +hidden"]) == 8


def test_unmatched_bracket_falls_back_to_literal_in_bash_and_errors_in_zsh(fx: dict) -> None:
    assert fx["data/[2026].csv"]["bash 3.2"] == {"data/[2026].csv"}
    assert fx["data/[2026].csv"]["bash nullglob"] == set()
    assert isinstance(fx["data/[2026].csv"]["zsh"], str)


def test_git_ignore_case_follows_the_filesystem(fx: dict) -> None:
    if not E.fs_case_insensitive(os.getcwd()):
        pytest.skip("case-sensitive filesystem: git sets core.ignorecase=false")
    assert "data/Report.CSV" in fx["*.csv"]["git ignore (fs case)"]
    assert "data/Report.CSV" not in fx["*.csv"]["pathspec (gitignore)"]


def test_evidence_section_2_matches_results() -> None:
    if not os.path.exists("results.json"):
        pytest.skip("evidence not built yet")
    sc = json.load(open("results.json"))["study"]["scored"]["intents"]
    a = sc["every CSV"]["matchers"]
    assert (sc["every CSV"]["want"], a["bash 3.2"]["matched"], a["glob recursive"]["matched"]) == (1021, 319, 735)
    b = sc["CSVs directly in data/"]["matchers"]
    assert b["fnmatch"]["extra"] == 215 and b["bash nocaseglob"]["missed"] == 0
