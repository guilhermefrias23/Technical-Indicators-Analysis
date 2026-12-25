"""
Averages with memory (EMA and Wilder), shared by the indicator groups.

WHAT THIS MODULE DOES
  - weight_of_newest_value_in_ema / weight_of_newest_value_in_wilder_average: how much today
    counts in each kind of average.
  - days_until_starting_value_is_negligible: how many days the average stays blank (decision 39).
  - warm_up_of_talib_wilder_average: the same for RSI and ATR, whose average TA-Lib calculates.
  - average_with_memory: the average itself, blank during its warm-up.

RULES
  - In our own averages the starting value is the first value available (decision 48), and each new value moves the
    average by: weight x (new value - previous average).
  - The average is blank until the starting value weighs less than the agreed maximum (1%).
  - Values are those of ONE ticker, in date order, over its full history (decision 40).

WHAT THIS MODULE DOES NOT DO
  - Choose settings (config/settings.yaml), or read or write files.
"""

from __future__ import annotations

import math

import pandas as pd


def weight_of_newest_value_in_ema(length_in_days: int) -> float:
    return 2 / (length_in_days + 1)


def weight_of_newest_value_in_wilder_average(length_in_days: int) -> float:
    return 1 / length_in_days


def days_until_starting_value_is_negligible(
    weight_of_newest_value: float, maximum_weight_of_starting_value: float
) -> int:
    """
    After k more days the starting value weighs (1 - weight of the newest value) to the power k.
    Returns the smallest k for which that is below the maximum.
    """
    exact_number_of_days = math.log(maximum_weight_of_starting_value) / math.log(1 - weight_of_newest_value)
    return math.floor(exact_number_of_days) + 1


def warm_up_of_talib_wilder_average(length_in_days: int, maximum_weight_of_starting_value: float) -> int:
    """
    Blank days of RSI and ATR. TA-Lib starts from the average of the first length_in_days changes
    (its first value comes after length_in_days days); that start must then weigh less than the
    maximum (decision 48).
    """
    return length_in_days + days_until_starting_value_is_negligible(
        weight_of_newest_value_in_wilder_average(length_in_days), maximum_weight_of_starting_value
    )


def average_with_memory(
    values: pd.Series, weight_of_newest_value: float, maximum_weight_of_starting_value: float
) -> pd.Series:
    """
    Blank values at the start of the series are skipped: the average starts at the first value
    that exists. That is how indicators built in stages wait for the previous stage.
    """
    average = values.ewm(alpha=weight_of_newest_value, adjust=False).mean()

    position_of_first_value = int(values.isna().sum())  # blanks can only be at the start
    if values.iloc[position_of_first_value:].isna().any():
        raise ValueError("average_with_memory accepts blank values only at the start of the series")
    warm_up_in_days = days_until_starting_value_is_negligible(
        weight_of_newest_value, maximum_weight_of_starting_value
    )
    average.iloc[: position_of_first_value + warm_up_in_days] = float("nan")
    return average
