"""
Momentum indicators: RSI, slow Stochastic, CCI and ROC (decision 43).

WHAT THIS MODULE DOES
  - One function per indicator: TA-Lib calculates the values (decision 47), then our own rules
    blank the days on which the value would mean nothing.
  - calculate_momentum_indicators: all the momentum columns for one ticker, with the agreed settings.
  - describe_momentum_indicators: one row per column for the dim_indicator table.

RULES
  - Every function receives the bars of ONE ticker, sorted by session_date, over its full history
    (decision 40), with the columns added by price_basis.add_adjusted_prices.
  - Prices are dividend-adjusted (decision 29). Only the "frozen price" test uses the stored
    prices (decision 34).
  - On a frozen price TA-Lib returns believable numbers (RSI 50, Stochastic 0, CCI 0), so those
    days are blanked here (decisions 33, 34 and 49).

WHAT THIS MODULE DOES NOT DO
  - Read or write files, or choose settings (config/settings.yaml).
  - Store levels or labels such as 70/30 or "overbought" (decision 43).
"""

from __future__ import annotations

import pandas as pd
import talib

from src.indicators.averages import (
    days_until_starting_value_is_negligible,
    weight_of_newest_value_in_wilder_average,
)
from src.indicators.price_basis import find_frozen_windows

# Built into TA-Lib, cannot be changed. Kept here only to describe the indicator.
commodity_channel_index_constant_in_talib = 0.015

# TA-Lib's code for "smooth with a simple moving average".
talib_simple_moving_average = 0


def relative_strength_index_warm_up(length_in_days: int, maximum_weight_of_starting_value: float) -> int:
    """
    TA-Lib starts from the average of the first length_in_days changes (its first value comes
    after length_in_days days); that start must then weigh less than the maximum (decision 48).
    """
    return length_in_days + days_until_starting_value_is_negligible(
        weight_of_newest_value_in_wilder_average(length_in_days), maximum_weight_of_starting_value
    )


def relative_strength_index(
    ticker_bars: pd.DataFrame, length_in_days: int, maximum_weight_of_starting_value: float
) -> pd.Series:
    """
    The part of the recent close-to-close movement that was upward (0 to 100).
    Blank during the warm-up and when the last length_in_days days are frozen.
    """
    rsi = pd.Series(
        talib.RSI(ticker_bars["adjusted_close"].to_numpy(dtype="float64"), timeperiod=length_in_days),
        index=ticker_bars.index,
    )
    rsi.iloc[: relative_strength_index_warm_up(length_in_days, maximum_weight_of_starting_value)] = float("nan")
    return rsi.mask(find_frozen_windows(ticker_bars, length_in_days))


def slow_stochastic(
    ticker_bars: pd.DataFrame, length_in_days: int, k_smoothing_length: int, d_length: int
) -> pd.DataFrame:
    """
    Raw %K: where the close is inside the range of the last length_in_days days (0 to 100).
    %K: average of the last raw values. %D: average of the last %K values.
    %K is blank if any raw value it needs comes from a frozen window; %D if any %K it needs is blank.
    """
    percent_k, percent_d = talib.STOCH(
        ticker_bars["adjusted_high"].to_numpy(dtype="float64"),
        ticker_bars["adjusted_low"].to_numpy(dtype="float64"),
        ticker_bars["adjusted_close"].to_numpy(dtype="float64"),
        fastk_period=length_in_days,
        slowk_period=k_smoothing_length, slowk_matype=talib_simple_moving_average,
        slowd_period=d_length, slowd_matype=talib_simple_moving_average,
    )
    stochastic = pd.DataFrame({"k": percent_k, "d": percent_d}, index=ticker_bars.index)

    # Computer rounding can land a hair outside 0 to 100.
    stochastic = stochastic.clip(lower=0, upper=100)

    raw_value_is_undefined = find_frozen_windows(ticker_bars, length_in_days).astype("float64")
    percent_k_is_blank = raw_value_is_undefined.rolling(k_smoothing_length, min_periods=1).max()
    percent_d_is_blank = percent_k_is_blank.rolling(d_length, min_periods=1).max()
    return pd.DataFrame({
        "k": stochastic["k"].mask(percent_k_is_blank > 0),
        "d": stochastic["d"].mask(percent_d_is_blank > 0),
    })


def commodity_channel_index(ticker_bars: pd.DataFrame, length_in_days: int) -> pd.Series:
    """
    How far the day's average price (high, low, close) is from its own recent average, compared
    with its usual distance. No upper or lower limit.
    Blank when the last length_in_days days are frozen, or when their average price is the same
    every day although each day has a range: both would be zero divided by zero.
    """
    high, low, close = (ticker_bars[name] for name in ["adjusted_high", "adjusted_low", "adjusted_close"])
    cci = pd.Series(
        talib.CCI(
            high.to_numpy(dtype="float64"), low.to_numpy(dtype="float64"), close.to_numpy(dtype="float64"),
            timeperiod=length_in_days,
        ),
        index=ticker_bars.index,
    )
    average_price_of_the_day = (high + low + close) / 3
    recent_average_prices = average_price_of_the_day.rolling(length_in_days)
    spread = recent_average_prices.max() - recent_average_prices.min()
    has_no_spread = spread <= 1e-9 * average_price_of_the_day  # equal, apart from computer rounding
    return cci.mask(find_frozen_windows(ticker_bars, length_in_days) | has_no_spread)


def rate_of_change(ticker_bars: pd.DataFrame, length_in_days: int) -> pd.Series:
    """Change of the adjusted close over length_in_days days, in %. Normal on frozen prices (0)."""
    return pd.Series(
        talib.ROC(ticker_bars["adjusted_close"].to_numpy(dtype="float64"), timeperiod=length_in_days),
        index=ticker_bars.index,
    )


# ---------------------------------------------------------------------------------------------
# All momentum columns together
# ---------------------------------------------------------------------------------------------

def _stochastic_column_names(momentum_settings: dict) -> dict[str, str]:
    setting = "_".join(
        str(momentum_settings[name])
        for name in ["stochastic_length", "stochastic_k_smoothing_length", "stochastic_d_length"]
    )
    return {"k": f"stochastic_k_{setting}", "d": f"stochastic_d_{setting}"}


def calculate_momentum_indicators(ticker_bars: pd.DataFrame, indicator_settings: dict) -> pd.DataFrame:
    """All momentum columns of one ticker, with exactly the same rows as ticker_bars."""
    momentum_settings = indicator_settings["momentum"]
    maximum_weight = indicator_settings["maximum_weight_of_starting_value"]

    rsi_columns = {
        f"rsi_{length}": relative_strength_index(ticker_bars, length, maximum_weight)
        for length in momentum_settings["relative_strength_index_lengths"]
    }
    stochastic = slow_stochastic(
        ticker_bars, momentum_settings["stochastic_length"],
        momentum_settings["stochastic_k_smoothing_length"], momentum_settings["stochastic_d_length"],
    )
    cci_length = momentum_settings["commodity_channel_index_length"]
    roc_columns = {
        f"roc_{length}": rate_of_change(ticker_bars, length)
        for length in momentum_settings["rate_of_change_lengths"]
    }
    return pd.concat([
        ticker_bars[["ticker", "session_date"]],
        pd.DataFrame(rsi_columns),
        stochastic.rename(columns=_stochastic_column_names(momentum_settings)),
        commodity_channel_index(ticker_bars, cci_length).rename(f"cci_{cci_length}"),
        pd.DataFrame(roc_columns),
    ], axis="columns")


def describe_momentum_indicators(indicator_settings: dict) -> list[dict]:
    """
    One row per momentum column, in the order of the table. warm_up_in_days = how many of the
    ticker's first available days have no value.
    """
    momentum_settings = indicator_settings["momentum"]
    maximum_weight = indicator_settings["maximum_weight_of_starting_value"]
    descriptions = []

    def add_description(
        column_name: str, indicator_name: str, settings: str, unit: str, warm_up_in_days: int, warm_up_rule: str
    ) -> None:
        descriptions.append({
            "column_name": column_name,
            "indicator_name": indicator_name,
            "indicator_group": "momentum",
            "settings": settings,
            "unit": unit,
            "price_basis": "dividend-adjusted",
            "warm_up_in_days": warm_up_in_days,
            "warm_up_rule": warm_up_rule,
        })

    full_window_rule = "blank until the window is full"

    for length in momentum_settings["relative_strength_index_lengths"]:
        add_description(
            f"rsi_{length}", "Relative strength index", f"length {length}", "index 0 to 100",
            relative_strength_index_warm_up(length, maximum_weight),
            f"blank until the starting value (average of the first {length} changes) weighs less than {maximum_weight:.0%}",
        )

    stochastic_length = momentum_settings["stochastic_length"]
    k_smoothing_length = momentum_settings["stochastic_k_smoothing_length"]
    d_length = momentum_settings["stochastic_d_length"]
    for output_name, column_name in _stochastic_column_names(momentum_settings).items():
        add_description(
            column_name, f"Slow Stochastic %{output_name.upper()}",
            f"length {stochastic_length}, %K smoothing {k_smoothing_length}, %D {d_length}", "index 0 to 100",
            (stochastic_length - 1) + (k_smoothing_length - 1) + (d_length - 1),
            "blank until the windows of both %K and %D are full",
        )

    cci_length = momentum_settings["commodity_channel_index_length"]
    add_description(
        f"cci_{cci_length}", "Commodity channel index",
        f"length {cci_length}, constant {commodity_channel_index_constant_in_talib}", "index without limits",
        cci_length - 1, full_window_rule,
    )
    for length in momentum_settings["rate_of_change_lengths"]:
        add_description(f"roc_{length}", "Rate of change", f"length {length}", "%", length, full_window_rule)
    return descriptions
