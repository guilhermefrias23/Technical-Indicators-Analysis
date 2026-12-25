"""
Volume indicators: OBV, Accumulation/Distribution, MFI, Chaikin Money Flow, average volume (decision 45).

WHAT THIS MODULE DOES
  - One function per indicator. TA-Lib calculates OBV, A/D and MFI; Chaikin and the average volume
    are our own code (decision 47).
  - calculate_volume_indicators: all the volume columns for one ticker, with the agreed settings.
  - describe_volume_indicators: one row per column for the dim_indicator table.

RULES
  - Every function receives the bars of ONE ticker, sorted by session_date, over its full history
    (decision 40), with the columns added by price_basis.add_adjusted_prices.
  - Prices are dividend-adjusted (decision 29); volume is used as Yahoo delivers it (decision 38).
  - "Frozen" is always tested on the stored prices (decision 34).
  - OBV and A/D are running totals: only their direction means something, never their level, and
    they must not be compared across tickers (decision 36).

WHAT THIS MODULE DOES NOT DO
  - Read or write files, or choose settings (config/settings.yaml).
  - Correct the volume before spin-offs, which is wrong for some tickers (decision 38).
"""

from __future__ import annotations

import pandas as pd
import talib

from src.indicators.price_basis import find_frozen_days, find_frozen_windows, largest_rounding_difference


def on_balance_volume(ticker_bars: pd.DataFrame) -> pd.Series:
    """
    Running total: adds the day's volume when the close rises, subtracts it when the close falls.
    Starts with the first day's volume. Does not move on frozen days, even if a dividend moves
    the adjusted close, nor on days whose adjusted close is unchanged apart from Yahoo's rounding
    (for example, when the price falls by exactly the dividend: decision 55).
    """
    close_is_unchanged = ticker_bars["adjusted_close"].diff().abs() <= largest_rounding_difference(ticker_bars)
    volume_that_counts = ticker_bars["volume"].mask(find_frozen_days(ticker_bars) | close_is_unchanged, 0)
    return pd.Series(
        talib.OBV(
            ticker_bars["adjusted_close"].to_numpy(dtype="float64"), volume_that_counts.to_numpy(dtype="float64")
        ),
        index=ticker_bars.index,
    )


def accumulation_distribution(ticker_bars: pd.DataFrame) -> pd.Series:
    """
    Running total of the volume, weighted by where the close is in the day's range (+1 at the
    high, -1 at the low). A day with high = low counts as zero (TA-Lib does this too).
    """
    return pd.Series(
        talib.AD(
            *(ticker_bars[name].to_numpy(dtype="float64")
              for name in ["adjusted_high", "adjusted_low", "adjusted_close", "volume"])
        ),
        index=ticker_bars.index,
    )


def money_flow_index(ticker_bars: pd.DataFrame, length_in_days: int) -> pd.Series:
    """
    The part of the recent traded money (average price x volume) that came on rising days (0 to 100).
    A day whose average price is unchanged, apart from Yahoo's rounding, counts on neither side.
    Blank when the last length_in_days days are frozen, or when no money flowed in either direction
    in those days (zero divided by zero; TA-Lib would show 0).
    """
    average_price = (
        ticker_bars["adjusted_high"] + ticker_bars["adjusted_low"] + ticker_bars["adjusted_close"]
    ) / 3
    average_price_moved = average_price.diff().abs() > largest_rounding_difference(ticker_bars)  # False on day 1
    volume_that_counts = ticker_bars["volume"].where(average_price_moved, 0)

    mfi = pd.Series(
        talib.MFI(
            *(ticker_bars[name].to_numpy(dtype="float64")
              for name in ["adjusted_high", "adjusted_low", "adjusted_close"]),
            volume_that_counts.to_numpy(dtype="float64"), timeperiod=length_in_days,
        ),
        index=ticker_bars.index,
    )
    no_money_flowed = volume_that_counts.rolling(length_in_days).max() == 0
    return mfi.mask(no_money_flowed | find_frozen_windows(ticker_bars, length_in_days))


def chaikin_money_flow(ticker_bars: pd.DataFrame, length_in_days: int) -> pd.Series:
    """
    The A/D volume of the last length_in_days days, as a share of their total volume (-1 to 1).
    A day with high = low counts as zero. Blank when there was no volume in the whole window.
    """
    high, low, close = (ticker_bars[name] for name in ["adjusted_high", "adjusted_low", "adjusted_close"])
    day_range = high - low
    position_in_range = (((close - low) - (high - close)) / day_range.where(day_range > 0)).fillna(0)

    total_volume = ticker_bars["volume"].rolling(length_in_days).sum()
    weighted_volume = (position_in_range * ticker_bars["volume"]).rolling(length_in_days).sum()
    return weighted_volume / total_volume.where(total_volume > 0)


def average_volume(ticker_bars: pd.DataFrame, length_in_days: int) -> pd.Series:
    """Average of the last length_in_days daily volumes, days without volume included (decision 30)."""
    return ticker_bars["volume"].rolling(length_in_days).mean()


# ---------------------------------------------------------------------------------------------
# All volume columns together
# ---------------------------------------------------------------------------------------------

def calculate_volume_indicators(ticker_bars: pd.DataFrame, indicator_settings: dict) -> pd.DataFrame:
    """All volume columns of one ticker, with exactly the same rows as ticker_bars."""
    volume_settings = indicator_settings["volume"]
    mfi_length = volume_settings["money_flow_index_length"]
    chaikin_length = volume_settings["chaikin_money_flow_length"]
    average_volume_length = volume_settings["average_volume_length"]
    return pd.concat([
        ticker_bars[["ticker", "session_date"]],
        on_balance_volume(ticker_bars).rename("obv"),
        accumulation_distribution(ticker_bars).rename("accumulation_distribution"),
        money_flow_index(ticker_bars, mfi_length).rename(f"mfi_{mfi_length}"),
        chaikin_money_flow(ticker_bars, chaikin_length).rename(f"chaikin_money_flow_{chaikin_length}"),
        average_volume(ticker_bars, average_volume_length).rename(f"average_volume_{average_volume_length}"),
    ], axis="columns")


def describe_volume_indicators(indicator_settings: dict) -> list[dict]:
    """
    One row per volume column, in the order of the table. warm_up_in_days = how many of the
    ticker's first available days have no value.
    """
    volume_settings = indicator_settings["volume"]
    mfi_length = volume_settings["money_flow_index_length"]
    chaikin_length = volume_settings["chaikin_money_flow_length"]
    average_volume_length = volume_settings["average_volume_length"]

    adjusted_prices = "dividend-adjusted"
    running_total_rule = "none: running total from the ticker's first day"
    full_window_rule = "blank until the window is full"
    return [
        {
            "column_name": column_name,
            "indicator_name": indicator_name,
            "indicator_group": "volume",
            "settings": settings,
            "unit": unit,
            "price_basis": price_basis,
            "warm_up_in_days": warm_up_in_days,
            "warm_up_rule": warm_up_rule,
        }
        for column_name, indicator_name, settings, unit, price_basis, warm_up_in_days, warm_up_rule in [
            ("obv", "On-balance volume", "none", "shares, only the direction matters", adjusted_prices,
             0, running_total_rule),
            ("accumulation_distribution", "Accumulation/Distribution", "none", "shares, only the direction matters",
             adjusted_prices, 0, running_total_rule),
            (f"mfi_{mfi_length}", "Money flow index", f"length {mfi_length}", "index 0 to 100", adjusted_prices,
             mfi_length, full_window_rule),
            (f"chaikin_money_flow_{chaikin_length}", "Chaikin money flow", f"length {chaikin_length}",
             "index -1 to 1", adjusted_prices, chaikin_length - 1, full_window_rule),
            (f"average_volume_{average_volume_length}", "Average volume", f"length {average_volume_length}",
             "shares a day", "none, volume only", average_volume_length - 1, full_window_rule),
        ]
    ]
