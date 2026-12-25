"""
Prices used by the indicators, and detection of frozen prices.

WHAT THIS MODULE DOES
  - add_adjusted_prices: adds the dividend-adjusted high, low and close (decision 29).
  - find_frozen_days: marks the days on which the price did not move at all.
  - find_frozen_windows: marks the days whose whole window of N days did not move. The
    indicators that must be blank on frozen prices use it (decisions 31, 33, 34 and 36).

RULES
  - "Frozen" is always tested on the STORED high, low and close, never on the adjusted ones,
    because a dividend moves adj_close even when the price did not move (decision 34).
  - Every function receives the bars of ONE ticker, sorted by session_date, over its full
    history (decision 40). A missing day has no row, so "the previous day" always means the
    previous AVAILABLE day (decision 30).

WHAT THIS MODULE DOES NOT DO
  - Read or write files, or change the stored prices.
"""

from __future__ import annotations

import pandas as pd


def add_adjusted_prices(ticker_bars: pd.DataFrame) -> pd.DataFrame:
    """
    Returns a copy with adjusted_high, adjusted_low and adjusted_close.
    adjusted_close is Yahoo's adj_close; high and low are multiplied by adj_close / close.
    """
    adjustment_factor = ticker_bars["adj_close"] / ticker_bars["close"]
    return ticker_bars.assign(
        adjusted_high=ticker_bars["high"] * adjustment_factor,
        adjusted_low=ticker_bars["low"] * adjustment_factor,
        adjusted_close=ticker_bars["adj_close"],
    )


def find_frozen_days(ticker_bars: pd.DataFrame) -> pd.Series:
    """
    True where high = low and the close equals the previous available close.
    The first day of a ticker is never frozen (there is nothing to compare it with).
    """
    day_has_no_range = ticker_bars["high"] == ticker_bars["low"]
    close_is_unchanged = ticker_bars["close"] == ticker_bars["close"].shift(1)
    return day_has_no_range & close_is_unchanged


def find_frozen_windows(ticker_bars: pd.DataFrame, window_length_in_days: int) -> pd.Series:
    """
    True where the last window_length_in_days days all traded at one single price
    (highest high = lowest low). False while the window is not full yet.
    """
    highest_high = ticker_bars["high"].rolling(window_length_in_days).max()
    lowest_low = ticker_bars["low"].rolling(window_length_in_days).min()
    return highest_high == lowest_low
