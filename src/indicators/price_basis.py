"""
Prices used by the indicators, and detection of frozen prices.

WHAT THIS MODULE DOES
  - add_adjusted_prices: adds the dividend-adjusted high, low and close (decisions 29 and 51).
  - largest_rounding_difference: below this, two price moves count as equal (decision 51).
  - find_frozen_days: marks the days on which the price did not move at all.
  - find_frozen_windows: marks the days whose whole window of N days did not move. The
    indicators that must be blank on frozen prices use it (decisions 31, 33, 34 and 36).

RULES
  - Yahoo rounds adj_close, so adj_close / close wobbles a little from day to day. Two equal
    prices would then differ after the adjustment, and indicators that ask a yes/no question
    (is today's low at or below the SAR?) would answer at random. So one single factor is used
    for all the days between two dividends (decision 51).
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


# Yahoo rounds the stored prices too: to about 6 decimals, and to about 7 significant digits.
# Checked on snapshot 20261210: rounding differences reach 0.6 times the limit built from these
# two values, and the smallest real price move is more than 5 times the limit.
rounding_of_stored_prices_in_price_units = 2.5e-6
rounding_of_stored_prices_as_share_of_price = 3e-7


class AdjustmentFactorNotConstant(Exception):
    """adj_close / close changed without a dividend: probably a missing dividend. The run must stop."""


def add_adjusted_prices(
    ticker_bars: pd.DataFrame,
    ex_dividend_dates: pd.DatetimeIndex,
    maximum_deviation_of_adjustment_factor: float,
) -> pd.DataFrame:
    """
    Returns a copy with adjusted_high, adjusted_low and adjusted_close: the stored prices
    multiplied by the factor of their period (the median of adj_close / close between two
    dividends). adjusted_close equals Yahoo's adj_close apart from Yahoo's rounding.
    """
    factor_of_each_day = ticker_bars["adj_close"] / ticker_bars["close"]

    # Period number = how many ex-dividend dates have passed. This also works when the ticker
    # has no bar on the ex-dividend date itself.
    period_of_each_day = ex_dividend_dates.sort_values().searchsorted(ticker_bars["session_date"], side="right")
    adjustment_factor = factor_of_each_day.groupby(period_of_each_day).transform("median")

    deviation = (factor_of_each_day / adjustment_factor - 1).abs()
    if deviation.max() > maximum_deviation_of_adjustment_factor:
        worst_day = ticker_bars.loc[deviation.idxmax()]
        raise AdjustmentFactorNotConstant(
            f"{worst_day['ticker']} {worst_day['session_date']:%Y-%m-%d}: adj_close / close is {deviation.max():.6%} "
            "away from its period's factor. Is a dividend missing in fact_corporate_actions?"
        )
    return ticker_bars.assign(
        adjusted_high=ticker_bars["high"] * adjustment_factor,
        adjusted_low=ticker_bars["low"] * adjustment_factor,
        adjusted_close=ticker_bars["close"] * adjustment_factor,
    )


def largest_rounding_difference(ticker_bars: pd.DataFrame) -> pd.Series:
    """
    The largest difference that Yahoo's rounding alone can cause between two price moves, in
    adjusted price units. Needs the columns added by add_adjusted_prices.
    """
    adjustment_factor = ticker_bars["adjusted_close"] / ticker_bars["close"]
    return (
        rounding_of_stored_prices_in_price_units * adjustment_factor
        + rounding_of_stored_prices_as_share_of_price * ticker_bars["adjusted_close"]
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
