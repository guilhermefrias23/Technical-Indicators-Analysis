"""
Structure indicators: 52-week high and low, swing points, support and resistance (decisions 37, 46 and 53).

WHAT THIS MODULE DOES
  - find_swing_points: the confirmed swing highs and lows of one ticker (the swing_points table).
  - One function per indicator: 52-week high and low, distance to a level, support and resistance.
  - calculate_structure_indicators: all the structure columns for one ticker, with the agreed settings.
  - describe_structure_indicators: one row per column for the dim_indicator table.

RULES
  - Every function receives the bars of ONE ticker, sorted by session_date, over its full
    history (decision 40).
  - Prices are the STORED ones (split-adjusted), never dividend-adjusted (decision 29).
  - A swing is only known some days after its peak. It is used from its confirmation date on,
    never from its peak date, otherwise past days would know the future (decision 37).
  - Swings count available days (decision 30); the 52-week window counts calendar days.

WHAT THIS MODULE DOES NOT DO
  - Read or write files, or choose settings (config/settings.yaml).
  - Group levels into zones, or turn a broken resistance into support (decisions 37 and 53).
  - Correct old levels for large special dividends (known limit, decision 53).
"""

from __future__ import annotations

import pandas as pd


# ---------------------------------------------------------------------------------------------
# Swing points
# ---------------------------------------------------------------------------------------------

def find_swing_points(ticker_bars: pd.DataFrame, days_on_each_side: int) -> pd.DataFrame:
    """
    One row per confirmed swing, by peak date: ticker, swing_type ("high" or "low"), price,
    peak_date, confirmation_date.

    A swing high is a day whose high is above those of the days_on_each_side days before, and at
    least equal to those of the days_on_each_side days after, so the first of equal highs counts.
    It is no swing when the price jumped and then did not move at all on the days after (high = low
    = the same price every day). If only the high repeats while the low moves, it is a real level.
    A swing low is the mirror image. A swing without enough days after it is not confirmed yet,
    so it is not returned.
    """
    swings_of_each_type = []
    # A swing low is a swing high of the prices with the sign changed.
    for swing_type, opposite_type, sign in [("high", "low", 1), ("low", "high", -1)]:
        price = sign * ticker_bars[swing_type]
        opposite_price = sign * ticker_bars[opposite_type]
        highest_before = price.shift(1).rolling(days_on_each_side).max()
        # The window that ends days_on_each_side days later holds exactly the days after the peak.
        highest_after = price.rolling(days_on_each_side).max().shift(-days_on_each_side)
        lowest_after = opposite_price.rolling(days_on_each_side).min().shift(-days_on_each_side)

        # Comparisons with blanks (not enough days before or after) are False.
        is_swing = (price > highest_before) & (price >= highest_after) & (lowest_after < price)
        confirmation_date = ticker_bars["session_date"].shift(-days_on_each_side)
        swings_of_each_type.append(pd.DataFrame({
            "ticker": ticker_bars["ticker"],
            "swing_type": pd.Series(swing_type, index=ticker_bars.index, dtype="str"),
            "price": ticker_bars[swing_type],
            "peak_date": ticker_bars["session_date"],
            "confirmation_date": confirmation_date,
        })[is_swing])
    return pd.concat(swings_of_each_type).sort_values(["peak_date", "swing_type"], ignore_index=True)


# ---------------------------------------------------------------------------------------------
# One function per indicator
# ---------------------------------------------------------------------------------------------

def high_and_low_of_calendar_weeks(ticker_bars: pd.DataFrame, calendar_weeks: int) -> pd.DataFrame:
    """
    Highest high and lowest low of the last calendar_weeks weeks (52 weeks = 364 calendar days),
    today included. Blank until the ticker's first bar is that old. Missing days are ignored.
    """
    window_length = pd.Timedelta(weeks=calendar_weeks)
    prices_by_date = ticker_bars.set_index("session_date")[["high", "low"]]
    highest_and_lowest = pd.DataFrame({
        "highest": prices_by_date["high"].rolling(window_length).max().to_numpy(),
        "lowest": prices_by_date["low"].rolling(window_length).min().to_numpy(),
    }, index=ticker_bars.index)
    has_enough_history = ticker_bars["session_date"] >= ticker_bars["session_date"].min() + window_length
    return highest_and_lowest.where(has_enough_history)


def distance_from_level(close: pd.Series, level: pd.Series) -> pd.Series:
    """How far the close is from the level, in % of the level (negative = below it)."""
    return 100 * (close / level - 1)


def support_and_resistance(ticker_bars: pd.DataFrame, swing_points: pd.DataFrame) -> pd.DataFrame:
    """
    Support = the most recent confirmed swing low below the close; resistance = the most recent
    confirmed swing high above it. A swing counts from its confirmation day on, compared with
    that day's close. Blank when there is no such swing. A level the price already closed
    through counts again when the price comes back; there is no age limit.
    """
    session_dates = ticker_bars["session_date"].to_numpy()
    close = ticker_bars["close"].to_numpy()
    levels = pd.DataFrame(float("nan"), index=ticker_bars.index, columns=["support", "resistance"])

    for swing_type, level_name in [("low", "support"), ("high", "resistance")]:
        level_of_each_day = levels[level_name].to_numpy(copy=True)
        swings = swing_points[swing_points["swing_type"] == swing_type].sort_values("confirmation_date")
        first_rows = session_dates.searchsorted(swings["confirmation_date"].to_numpy())
        # From the oldest swing to the newest: a newer level replaces an older one wherever it is
        # on the right side of the close, so the most recent valid level is the one that stays.
        for swing_price, first_row in zip(swings["price"].to_numpy(), first_rows):
            close_since_confirmation = close[first_row:]
            level_is_valid = (
                close_since_confirmation > swing_price if swing_type == "low"
                else close_since_confirmation < swing_price
            )
            level_of_each_day[first_row:][level_is_valid] = swing_price
        levels[level_name] = level_of_each_day
    return levels


# ---------------------------------------------------------------------------------------------
# All structure columns together
# ---------------------------------------------------------------------------------------------

def calculate_structure_indicators(ticker_bars: pd.DataFrame, indicator_settings: dict) -> pd.DataFrame:
    """All structure columns of one ticker, with exactly the same rows as ticker_bars."""
    structure_settings = indicator_settings["structure"]
    weeks = structure_settings["high_low_calendar_weeks"]

    high_and_low = high_and_low_of_calendar_weeks(ticker_bars, weeks)
    swing_points = find_swing_points(ticker_bars, structure_settings["days_on_each_side_of_a_swing"])
    return pd.concat([
        ticker_bars[["ticker", "session_date"]],
        high_and_low["highest"].rename(f"high_{weeks}_weeks"),
        high_and_low["lowest"].rename(f"low_{weeks}_weeks"),
        distance_from_level(ticker_bars["close"], high_and_low["highest"]).rename(f"distance_from_high_{weeks}_weeks"),
        distance_from_level(ticker_bars["close"], high_and_low["lowest"]).rename(f"distance_from_low_{weeks}_weeks"),
        support_and_resistance(ticker_bars, swing_points),
    ], axis="columns")


def describe_structure_indicators(indicator_settings: dict) -> list[dict]:
    """
    One row per structure column, in the order of the table. warm_up_in_days is blank for all of
    them: it varies by ticker, because it depends on calendar days or on the first swing.
    """
    structure_settings = indicator_settings["structure"]
    weeks = structure_settings["high_low_calendar_weeks"]
    days_on_each_side = structure_settings["days_on_each_side_of_a_swing"]

    window_settings = f"{weeks} calendar weeks, today included"
    swing_settings = f"swings with {days_on_each_side} days on each side"
    window_rule = f"blank until the ticker's first bar is {weeks} weeks old"
    swing_rule = "blank while no confirmed swing is on that side of the close"
    return [
        {
            "column_name": column_name,
            "indicator_name": indicator_name,
            "indicator_group": "structure",
            "settings": settings,
            "unit": unit,
            "price_basis": "stored prices, split-adjusted only",
            "warm_up_in_days": None,
            "warm_up_rule": warm_up_rule,
        }
        for column_name, indicator_name, settings, unit, warm_up_rule in [
            (f"high_{weeks}_weeks", f"{weeks}-week high", window_settings, "price", window_rule),
            (f"low_{weeks}_weeks", f"{weeks}-week low", window_settings, "price", window_rule),
            (f"distance_from_high_{weeks}_weeks", f"Distance of the close from the {weeks}-week high",
             window_settings, "% of the high, 0 or negative", window_rule),
            (f"distance_from_low_{weeks}_weeks", f"Distance of the close from the {weeks}-week low",
             window_settings, "% of the low, 0 or positive", window_rule),
            ("support", "Support: most recent confirmed swing low below the close",
             swing_settings, "price", swing_rule),
            ("resistance", "Resistance: most recent confirmed swing high above the close",
             swing_settings, "price", swing_rule),
        ]
    ]
