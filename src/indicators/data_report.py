"""
The indicator data report: missing days and frozen prices, one row per ticker.

WHAT THIS MODULE DOES
  - Counts the trading days without a bar, between the ticker's first bar and the last
    trading day of the calendar (decision 30).
  - Counts the frozen days and finds the longest frozen stretch (decision 32).

WHAT THIS MODULE DOES NOT DO
  - Block anything or change any value: the report is information only.
"""

from __future__ import annotations

import pandas as pd

from src.indicators.price_basis import find_frozen_days

report_date_columns = [
    "first_session_date", "last_session_date", "last_missing_date",
    "longest_frozen_stretch_start", "longest_frozen_stretch_end", "last_frozen_date",
]


def describe_missing_days(session_dates: pd.Series, trading_days: pd.DatetimeIndex) -> dict:
    """trading_days: every trading day of the calendar, sorted."""
    expected_days = trading_days[trading_days >= session_dates.iloc[0]]
    day_is_missing = pd.Series(~expected_days.isin(session_dates), index=expected_days)
    # Days in the same run of consecutive missing days share the same number of earlier bars.
    gap_lengths = day_is_missing.groupby((~day_is_missing).cumsum()).sum()
    missing_days = expected_days[day_is_missing.to_numpy()]
    return {
        "missing_days": len(missing_days),
        "longest_gap_in_days": int(gap_lengths.max()),
        "last_missing_date": missing_days[-1] if len(missing_days) else pd.NaT,
    }


def describe_frozen_days(ticker_bars: pd.DataFrame) -> dict:
    """A frozen stretch is a run of consecutive frozen days; the earliest longest one is reported."""
    day_is_frozen = find_frozen_days(ticker_bars)
    if not day_is_frozen.any():
        return {
            "frozen_days": 0, "longest_frozen_stretch_in_days": 0,
            "longest_frozen_stretch_start": pd.NaT, "longest_frozen_stretch_end": pd.NaT,
            "last_frozen_date": pd.NaT,
        }
    # Consecutive frozen days share the same number of earlier days that did move.
    stretch_number = (~day_is_frozen).cumsum()[day_is_frozen]
    frozen_dates = ticker_bars.loc[day_is_frozen, "session_date"]
    stretches = frozen_dates.groupby(stretch_number).agg(["size", "min", "max"])
    longest_stretch = stretches.loc[stretches["size"].idxmax()]
    return {
        "frozen_days": int(day_is_frozen.sum()),
        "longest_frozen_stretch_in_days": int(longest_stretch["size"]),
        "longest_frozen_stretch_start": longest_stretch["min"],
        "longest_frozen_stretch_end": longest_stretch["max"],
        "last_frozen_date": frozen_dates.iloc[-1],
    }


def build_indicator_data_report(fact_bars: pd.DataFrame, trading_days: pd.DatetimeIndex) -> pd.DataFrame:
    """fact_bars: every ticker, sorted by ticker and session_date."""
    report_rows = []
    for ticker_symbol, ticker_bars in fact_bars.groupby("ticker", sort=True):
        report_rows.append({
            "ticker": ticker_symbol,
            "first_session_date": ticker_bars["session_date"].iloc[0],
            "last_session_date": ticker_bars["session_date"].iloc[-1],
            "available_days": len(ticker_bars),
            **describe_missing_days(ticker_bars["session_date"], trading_days),
            **describe_frozen_days(ticker_bars),
        })
    data_report = pd.DataFrame(report_rows)
    for date_column in report_date_columns:
        data_report[date_column] = pd.to_datetime(data_report[date_column])
    return data_report
