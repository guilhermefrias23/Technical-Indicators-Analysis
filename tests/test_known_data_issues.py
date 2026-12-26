"""Tests of src/viz/known_data_issues.py: the owner's list of known data problems."""

from __future__ import annotations

import pandas as pd
import pytest

from src.common.paths import known_data_issues_csv_path, universe_csv_file_path
from src.common.universe import load_universe_table
from src.viz.known_data_issues import KnownDataIssuesNotUsable, issues_as_positions, load_known_data_issues

header = "ticker,issue_type,start_date,end_date,note\n"
four_days = pd.Series(pd.to_datetime(["2026-11-02", "2026-11-03", "2026-11-05", "2026-11-06"]))


def load_from_text(tmp_path, text: str) -> pd.DataFrame:
    file_path = tmp_path / "issues.csv"
    file_path.write_text(header + text, encoding="utf-8-sig")
    return load_known_data_issues(file_path, {"AAA", "BBB"})


def test_the_real_file_is_correct():
    tickers = set(load_universe_table(universe_csv_file_path)["symbol"])
    issues = load_known_data_issues(known_data_issues_csv_path, tickers)
    assert "FERG" in set(issues["ticker"])


def test_positions_accept_both_date_formats_an_empty_start_and_days_without_prices(tmp_path):
    issues = load_from_text(
        tmp_path,
        "AAA,unreliable_period,,03/11/2026,Old\n,,,,\n"
        "AAA,unreliable_volume,2026-11-04,2026-11-05,Volume\nBBB,unreliable_period,,2026-11-06,Other\n",
    )
    assert issues_as_positions(issues, "AAA", four_days) == [
        {"type": "unreliable_period", "first_day": 0, "last_day": 1, "note": "Old"},
        # 4 Nov has no prices, so the problem starts on the next available day.
        {"type": "unreliable_volume", "first_day": 2, "last_day": 2, "note": "Volume"},
    ]
    assert issues_as_positions(issues, "CCC", four_days) == []


@pytest.mark.parametrize("row, message", [
    ("ZZZ,unreliable_period,,2026-11-03,Note", "line 2: ticker 'ZZZ'"),
    ("AAA,odd_type,,2026-11-03,Note", "issue_type 'odd_type'"),
    ("AAA,unreliable_period,,2026-13-03,Note", "is not a date"),
    ("AAA,unreliable_period,,,Note", "end_date is empty"),
    ("AAA,unreliable_period,2026-11-05,2026-11-03,Note", "after end_date"),
    ("AAA,false_price_drop,,2026-11-03,Note", "must be the same"),
    ("AAA,unreliable_period,,2026-11-03,", "note is empty"),
])
def test_stops_at_a_mistake(tmp_path, row, message):
    with pytest.raises(KnownDataIssuesNotUsable, match=message):
        load_from_text(tmp_path, row + "\n")


@pytest.mark.parametrize("dates", ["2026-11-04,2026-11-04", "2026-11-05,2026-11-09"])
def test_stops_when_the_days_have_no_prices(tmp_path, dates):
    issues = load_from_text(tmp_path, f"AAA,unreliable_volume,{dates},Note\n")
    with pytest.raises(KnownDataIssuesNotUsable, match="does not match the days with prices"):
        issues_as_positions(issues, "AAA", four_days)
