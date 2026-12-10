"""Test of the stale-ticker check of the ingest script (decision 24)."""

from __future__ import annotations

from src.ingest.extract_full_snapshot import find_stale_tickers


def test_stale_tickers_are_those_ending_before_the_snapshot_most_recent_session():
    per_ticker_results = {
        "AAPL": {"status": "SAVED", "last_session_date": "2026-12-09"},
        "TECH": {"status": "SAVED", "last_session_date": "2026-12-01"},
        "FAIL": {"status": "FAILED", "attempts_made": 10},  # failed tickers are never "stale"
    }
    assert find_stale_tickers(per_ticker_results) == ("2026-12-09", ["TECH"])
    assert find_stale_tickers({}) == (None, [])
