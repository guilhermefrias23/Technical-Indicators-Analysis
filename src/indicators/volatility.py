"""
Volatility indicators: Bollinger Bands, ATR, Keltner Channels and historical volatility (decision 44).

WHAT THIS MODULE DOES
  - One function per indicator. TA-Lib calculates Bollinger and ATR; Keltner combines TA-Lib's ATR
    with our EMA; historical volatility is our own code (decision 47).
  - calculate_volatility_indicators: all the volatility columns for one ticker, agreed settings.
  - describe_volatility_indicators: one row per column for the dim_indicator table.

RULES
  - Every function receives the bars of ONE ticker, sorted by session_date, over its full history
    (decision 40), with the columns added by price_basis.add_adjusted_prices.
  - Prices are dividend-adjusted (decision 29).
  - Frozen prices are calculated normally: zero volatility is the right answer (decision 35).
    Only %B is blank then, because it would be zero divided by zero (decision 50).
  - Lower bands below zero are kept as calculated (decision 50).

WHAT THIS MODULE DOES NOT DO
  - Read or write files, or choose settings (config/settings.yaml).
  - Store the middle lines: they are sma_20 and ema_20 in the trend table (decision 44).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import talib

from src.indicators.averages import (
    days_until_starting_value_is_negligible,
    warm_up_of_talib_wilder_average,
    weight_of_newest_value_in_ema,
)
from src.indicators.price_basis import find_frozen_windows
from src.indicators.trend import exponential_moving_average

# TA-Lib's code for "the middle band is a simple moving average".
talib_simple_moving_average = 0


def bollinger_bands(
    ticker_bars: pd.DataFrame, length_in_days: int, number_of_standard_deviations: float
) -> pd.DataFrame:
    """
    Upper and lower band: average close plus and minus N standard deviations (dividing by N days).
    width_percent: distance between the bands, as a % of the middle band.
    percent_b: where the close is between the bands (0 = lower, 1 = upper, can go outside).
    percent_b is blank when the bands have no width, or when the stored price was frozen for the
    whole window (a dividend inside it would give a width that no trade caused).
    """
    adjusted_close = ticker_bars["adjusted_close"]
    upper_band, middle_band, lower_band = (
        pd.Series(band, index=ticker_bars.index)
        for band in talib.BBANDS(
            adjusted_close.to_numpy(dtype="float64"), timeperiod=length_in_days,
            nbdevup=number_of_standard_deviations, nbdevdn=number_of_standard_deviations,
            matype=talib_simple_moving_average,
        )
    )
    width = upper_band - lower_band
    has_no_width = width <= 1e-9 * middle_band  # zero, apart from computer rounding
    percent_b_is_blank = has_no_width | find_frozen_windows(ticker_bars, length_in_days)
    return pd.DataFrame({
        "upper": upper_band,
        "lower": lower_band,
        "width_percent": 100 * width / middle_band,
        "percent_b": (adjusted_close - lower_band) / width.mask(percent_b_is_blank),
    })


def average_true_range(
    ticker_bars: pd.DataFrame, length_in_days: int, maximum_weight_of_starting_value: float
) -> pd.Series:
    """
    Average daily range, including overnight jumps, in price units. Blank during the warm-up.
    """
    atr = pd.Series(
        talib.ATR(
            ticker_bars["adjusted_high"].to_numpy(dtype="float64"),
            ticker_bars["adjusted_low"].to_numpy(dtype="float64"),
            ticker_bars["adjusted_close"].to_numpy(dtype="float64"),
            timeperiod=length_in_days,
        ),
        index=ticker_bars.index,
    )
    atr.iloc[: warm_up_of_talib_wilder_average(length_in_days, maximum_weight_of_starting_value)] = float("nan")
    return atr


def keltner_channels(
    ticker_bars: pd.DataFrame,
    moving_average_length: int,
    average_true_range_length: int,
    average_true_range_multiplier: float,
    maximum_weight_of_starting_value: float,
) -> pd.DataFrame:
    """Upper and lower channel: EMA of the close plus and minus N times the ATR."""
    middle_line = exponential_moving_average(
        ticker_bars["adjusted_close"], moving_average_length, maximum_weight_of_starting_value
    )
    distance = average_true_range_multiplier * average_true_range(
        ticker_bars, average_true_range_length, maximum_weight_of_starting_value
    )
    return pd.DataFrame({"upper": middle_line + distance, "lower": middle_line - distance})


def historical_volatility(
    ticker_bars: pd.DataFrame, length_in_days: int, trading_days_per_year: int
) -> pd.Series:
    """
    Standard deviation (dividing by N - 1) of the last length_in_days daily log returns,
    annualised, in %. Exactly 0 when the price did not change in the whole window.
    """
    daily_log_returns = np.log(ticker_bars["adjusted_close"]).diff()
    daily_volatility = daily_log_returns.rolling(length_in_days).std(ddof=1)

    # The rolling calculation can leave a tiny rounding remainder instead of 0.
    price_did_not_change = daily_log_returns.abs().rolling(length_in_days).max() == 0
    daily_volatility = daily_volatility.mask(price_did_not_change, 0.0)
    return 100 * daily_volatility * math.sqrt(trading_days_per_year)


# ---------------------------------------------------------------------------------------------
# All volatility columns together
# ---------------------------------------------------------------------------------------------

def _volatility_column_names(volatility_settings: dict) -> dict[str, dict[str, str]]:
    """The stored name of each output of Bollinger and Keltner."""
    bollinger_setting = "_".join(
        f"{volatility_settings[name]:g}" for name in ["bollinger_length", "bollinger_standard_deviations"]
    )
    keltner_setting = "_".join(
        f"{volatility_settings[name]:g}" for name in [
            "keltner_exponential_moving_average_length", "keltner_average_true_range_length",
            "keltner_average_true_range_multiplier",
        ]
    )
    return {
        "bollinger": {
            "upper": f"bollinger_upper_{bollinger_setting}",
            "lower": f"bollinger_lower_{bollinger_setting}",
            "width_percent": f"bollinger_width_{bollinger_setting}_percent",
            "percent_b": f"bollinger_percent_b_{bollinger_setting}",
        },
        "keltner": {
            "upper": f"keltner_upper_{keltner_setting}",
            "lower": f"keltner_lower_{keltner_setting}",
        },
    }


def calculate_volatility_indicators(ticker_bars: pd.DataFrame, indicator_settings: dict) -> pd.DataFrame:
    """All volatility columns of one ticker, with exactly the same rows as ticker_bars."""
    volatility_settings = indicator_settings["volatility"]
    maximum_weight = indicator_settings["maximum_weight_of_starting_value"]
    column_names = _volatility_column_names(volatility_settings)

    bollinger = bollinger_bands(
        ticker_bars, volatility_settings["bollinger_length"], volatility_settings["bollinger_standard_deviations"]
    )
    atr_length = volatility_settings["average_true_range_length"]
    atr = average_true_range(ticker_bars, atr_length, maximum_weight)
    keltner = keltner_channels(
        ticker_bars, volatility_settings["keltner_exponential_moving_average_length"],
        volatility_settings["keltner_average_true_range_length"],
        volatility_settings["keltner_average_true_range_multiplier"], maximum_weight,
    )
    historical_volatility_columns = {
        f"historical_volatility_{length}": historical_volatility(
            ticker_bars, length, volatility_settings["trading_days_per_year"]
        )
        for length in volatility_settings["historical_volatility_lengths"]
    }
    return pd.concat([
        ticker_bars[["ticker", "session_date"]],
        bollinger.rename(columns=column_names["bollinger"]),
        atr.rename(f"atr_{atr_length}"),
        (100 * atr / ticker_bars["adjusted_close"]).rename(f"atr_{atr_length}_percent"),
        keltner.rename(columns=column_names["keltner"]),
        pd.DataFrame(historical_volatility_columns),
    ], axis="columns")


def describe_volatility_indicators(indicator_settings: dict) -> list[dict]:
    """
    One row per volatility column, in the order of the table. warm_up_in_days = how many of the
    ticker's first available days have no value.
    """
    volatility_settings = indicator_settings["volatility"]
    maximum_weight = indicator_settings["maximum_weight_of_starting_value"]
    column_names = _volatility_column_names(volatility_settings)
    descriptions = []

    def add_description(
        column_name: str, indicator_name: str, settings: str, unit: str, warm_up_in_days: int, warm_up_rule: str
    ) -> None:
        descriptions.append({
            "column_name": column_name,
            "indicator_name": indicator_name,
            "indicator_group": "volatility",
            "settings": settings,
            "unit": unit,
            "price_basis": "dividend-adjusted",
            "warm_up_in_days": warm_up_in_days,
            "warm_up_rule": warm_up_rule,
        })

    full_window_rule = "blank until the window is full"
    memory_rule = f"blank until the starting value weighs less than {maximum_weight:.0%}"

    bollinger_length = volatility_settings["bollinger_length"]
    for output_name, indicator_name, unit in [
        ("upper", "Bollinger upper band", "price"),
        ("lower", "Bollinger lower band", "price"),
        ("width_percent", "Bollinger band width", "% of the middle band"),
        ("percent_b", "Bollinger %B", "0 = lower band, 1 = upper band"),
    ]:
        add_description(
            column_names["bollinger"][output_name], indicator_name,
            f"length {bollinger_length}, standard deviations {volatility_settings['bollinger_standard_deviations']:g}",
            unit, bollinger_length - 1, full_window_rule,
        )

    atr_length = volatility_settings["average_true_range_length"]
    for column_name, unit in [
        (f"atr_{atr_length}", "price"), (f"atr_{atr_length}_percent", "% of adjusted close")
    ]:
        add_description(column_name, "Average true range", f"length {atr_length}", unit,
                        warm_up_of_talib_wilder_average(atr_length, maximum_weight), memory_rule)

    # Keltner waits for the slower of its two parts.
    ema_length = volatility_settings["keltner_exponential_moving_average_length"]
    keltner_atr_length = volatility_settings["keltner_average_true_range_length"]
    keltner_warm_up = max(
        days_until_starting_value_is_negligible(weight_of_newest_value_in_ema(ema_length), maximum_weight),
        warm_up_of_talib_wilder_average(keltner_atr_length, maximum_weight),
    )
    for output_name, column_name in column_names["keltner"].items():
        add_description(
            column_name, f"Keltner {output_name} channel",
            f"EMA {ema_length}, ATR {keltner_atr_length}, "
            f"multiplier {volatility_settings['keltner_average_true_range_multiplier']:g}",
            "price", keltner_warm_up, f"{memory_rule}, for both the EMA and the ATR",
        )

    trading_days_per_year = volatility_settings["trading_days_per_year"]
    for length in volatility_settings["historical_volatility_lengths"]:
        add_description(
            f"historical_volatility_{length}", "Historical volatility",
            f"length {length}, annualised with {trading_days_per_year} days", "% a year",
            length, full_window_rule,
        )
    return descriptions
