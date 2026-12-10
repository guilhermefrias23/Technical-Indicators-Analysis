"""Tests of the row-level checks in src/quality/quality_checks.py (made-up data, real rules file)."""

from __future__ import annotations

import copy

import pytest

from src.common.paths import quality_rules_file_path
from src.common.trading_calendar import trading_days_as_text
from src.quality.quality_checks import (
    find_failing_rows_per_check,
    load_quality_rules,
    verify_rules_match_implemented_checks,
)

quality_rules = load_quality_rules(quality_rules_file_path)
december_2026_trading_days = set(trading_days_as_text("NYSE", "2026-12-01", "2026-12-31"))


def good_record(**overrides) -> dict:
    """A raw row that passes every check (2026-12-08 is a Tuesday, an NYSE trading day)."""
    record = {
        "ticker": "AAPL", "session_date": "2026-12-08",
        "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5, "adj_close": 10.4,
        "volume": 1000, "dividends": 0.0, "stock_splits": 0.0,
        "source": "yfinance", "fetched_at_utc": "2026-12-10T10:00:00Z",
    }
    record.update(overrides)
    return record


def failed_check_ids_per_row(records: list[dict], active_tickers=frozenset({"AAPL"})) -> list[set[str]]:
    failing_rows_per_check = find_failing_rows_per_check(
        records, "AAPL", set(active_tickers), "yfinance", december_2026_trading_days, quality_rules
    )
    return [
        {check_id for check_id, failing_rows in failing_rows_per_check.items() if failing_rows[row_position]}
        for row_position in range(len(records))
    ]


def test_clean_row_and_zero_volume_pass_every_check():
    assert failed_check_ids_per_row([good_record(), good_record(session_date="2026-12-09", volume=0)]) == [set(), set()]


@pytest.mark.parametrize(
    ("overrides", "expected_failed_checks"),
    [
        ({"close": None}, {"R01"}),
        ({"open": "10.0"}, {"R02"}),            # number stored as text
        ({"dividends": True}, {"R02"}),         # true/false is not a number
        ({"volume": 1000.0}, {"R03"}),          # volume with decimals
        ({"source": 1}, {"R04"}),
        ({"ticker": "MSFT"}, {"R05"}),          # does not match the file name
        ({"session_date": "2026-02-30"}, {"R06"}),
        ({"session_date": "2026-12-8"}, {"R06"}),
        ({"source": "yahoo"}, {"R07"}),
        ({"fetched_at_utc": "2026-12-10 10:00:00"}, {"R08"}),
        ({"adj_close": 0.0}, {"R09"}),
        ({"volume": -1}, {"R10"}),
        ({"dividends": -0.1}, {"R11"}),
        ({"stock_splits": -2.0}, {"R12"}),
        ({"open": 12.0}, {"R14"}),              # open above high
        ({"close": 8.0}, {"R15"}),              # close below low
        ({"session_date": "2026-12-25", "fetched_at_utc": "2026-12-31T10:00:00Z"}, {"R17"}),  # Christmas
        ({"session_date": "2026-12-12", "fetched_at_utc": "2026-12-31T10:00:00Z"}, {"R17"}),  # Saturday
        ({"session_date": "2026-12-11"}, {"R18"}),  # after the fetch date
    ],
)
def test_each_bad_value_fails_only_its_own_check(overrides, expected_failed_checks):
    assert failed_check_ids_per_row([good_record(**overrides)]) == [expected_failed_checks]


def test_missing_key_fails_r01():
    record_without_close = good_record()
    del record_without_close["close"]
    assert failed_check_ids_per_row([record_without_close]) == [{"R01"}]


def test_high_below_low_fails_r13():
    assert "R13" in failed_check_ids_per_row([good_record(high=8.0, low=9.0, open=8.5, close=8.5)])[0]


def test_inactive_ticker_fails_r05():
    assert failed_check_ids_per_row([good_record()], active_tickers=frozenset()) == [{"R05"}]


def test_every_copy_of_a_duplicated_date_fails_d01():
    assert failed_check_ids_per_row([good_record(), good_record(close=10.6), good_record(session_date="2026-12-09")]) == [
        {"D01"}, {"D01"}, set(),
    ]


def test_rules_file_and_code_must_declare_the_same_checks():
    verify_rules_match_implemented_checks(quality_rules)
    rules_with_unknown_check = copy.deepcopy(quality_rules)
    rules_with_unknown_check["row_level_checks"].append({"id": "R99", "name": "x", "rule": "x"})
    with pytest.raises(ValueError, match="R99"):
        verify_rules_match_implemented_checks(rules_with_unknown_check)
