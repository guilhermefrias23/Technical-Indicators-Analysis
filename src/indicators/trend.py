"""
Trend indicators: SMA, EMA, MACD, ADX (+DI, -DI), Parabolic SAR and Ichimoku (decision 42).

WHAT THIS MODULE DOES
  - One function per indicator, each returning one or more columns.
  - calculate_trend_indicators: all the trend columns for one ticker, using the agreed settings.
  - describe_trend_indicators: one row per column for the dim_indicator table.

RULES
  - Every function receives the bars of ONE ticker, sorted by session_date, over its full history
    (decision 40), with the columns added by price_basis.add_adjusted_prices.
  - Prices are dividend-adjusted (decision 29). Only the "frozen price" test uses the stored
    prices (decision 34).
  - Lengths are counted in available days (decision 30).
  - An indicator is blank during its warm-up (decisions 39 and 48).

WHAT THIS MODULE DOES NOT DO
  - Read or write files, or choose settings (config/settings.yaml).
  - Shift the Ichimoku lines 26 days ahead: that is done only when drawing (decision 31).
  - Store crossings or labels such as "uptrend" (decision 42).
"""

from __future__ import annotations

import math

import pandas as pd

from src.indicators.averages import (
    average_with_memory,
    days_until_starting_value_is_negligible,
    weight_of_newest_value_in_ema,
    weight_of_newest_value_in_wilder_average,
)
from src.indicators.price_basis import find_frozen_windows, largest_rounding_difference


# ---------------------------------------------------------------------------------------------
# Moving averages and MACD
# ---------------------------------------------------------------------------------------------

def simple_moving_average(values: pd.Series, length_in_days: int) -> pd.Series:
    return values.rolling(length_in_days).mean()


def exponential_moving_average(
    values: pd.Series, length_in_days: int, maximum_weight_of_starting_value: float
) -> pd.Series:
    return average_with_memory(
        values, weight_of_newest_value_in_ema(length_in_days), maximum_weight_of_starting_value
    )


def moving_average_convergence_divergence(
    adjusted_close: pd.Series,
    fast_length: int,
    slow_length: int,
    signal_length: int,
    maximum_weight_of_starting_value: float,
) -> pd.DataFrame:
    """
    line = fast EMA - slow EMA; signal = EMA of the line; histogram = line - signal.
    Each one also as a % of that day's adjusted close (decision 35).
    """
    line = (
        exponential_moving_average(adjusted_close, fast_length, maximum_weight_of_starting_value)
        - exponential_moving_average(adjusted_close, slow_length, maximum_weight_of_starting_value)
    )
    signal = exponential_moving_average(line, signal_length, maximum_weight_of_starting_value)
    histogram = line - signal
    return pd.DataFrame({
        "line": line,
        "signal": signal,
        "histogram": histogram,
        "line_percent": 100 * line / adjusted_close,
        "signal_percent": 100 * signal / adjusted_close,
        "histogram_percent": 100 * histogram / adjusted_close,
    })


# ---------------------------------------------------------------------------------------------
# ADX
# ---------------------------------------------------------------------------------------------

def true_range(ticker_bars: pd.DataFrame) -> pd.Series:
    """
    The day's range, extended to the previous close if the price jumped overnight.
    Blank on the first day, which has no previous close.
    """
    previous_close = ticker_bars["adjusted_close"].shift(1)
    highest_price = ticker_bars["adjusted_high"].where(ticker_bars["adjusted_high"] > previous_close, previous_close)
    lowest_price = ticker_bars["adjusted_low"].where(ticker_bars["adjusted_low"] < previous_close, previous_close)
    return highest_price - lowest_price


def average_directional_index(
    ticker_bars: pd.DataFrame, length_in_days: int, maximum_weight_of_starting_value: float
) -> pd.DataFrame:
    """
    +DI and -DI: the part of the recent range made by upward and by downward movement (0 to 100).
    ADX: how strong the trend is, in either direction (0 to 100).
    All three are blank when the price did not move at all in the last length_in_days days; the
    calculation goes on underneath, so they return on the first day the price moves.
    """
    weight_of_newest_value = weight_of_newest_value_in_wilder_average(length_in_days)

    def wilder_average(values: pd.Series) -> pd.Series:
        return average_with_memory(values, weight_of_newest_value, maximum_weight_of_starting_value)

    # Step 1: how far today's high went above yesterday's, and today's low below yesterday's.
    # Only the larger of the two counts, and only if positive. If they are equal, apart from
    # Yahoo's rounding, neither counts (decision 51).
    move_up = ticker_bars["adjusted_high"].diff()
    move_down = -ticker_bars["adjusted_low"].diff()
    rounding_size = largest_rounding_difference(ticker_bars)
    upward_movement = move_up.where((move_up - move_down > rounding_size) & (move_up > 0), 0.0)
    downward_movement = move_down.where((move_down - move_up > rounding_size) & (move_down > 0), 0.0)
    upward_movement.iloc[:1] = float("nan")  # the first day has no previous day
    downward_movement.iloc[:1] = float("nan")

    # Step 2: +DI and -DI. Blank while the price has never moved (range of zero).
    average_true_range = wilder_average(true_range(ticker_bars))
    average_true_range = average_true_range.where(average_true_range > 0)
    plus_di = 100 * wilder_average(upward_movement) / average_true_range
    minus_di = 100 * wilder_average(downward_movement) / average_true_range

    # Step 3: ADX, the average of the relative difference between the two. It waits until there
    # has been some directional movement.
    sum_of_both = plus_di + minus_di
    directional_index = 100 * (plus_di - minus_di).abs() / sum_of_both.where(sum_of_both > 0)
    adx = wilder_average(directional_index)

    # Step 4: blank on frozen prices.
    price_moved = ~find_frozen_windows(ticker_bars, length_in_days)
    return pd.DataFrame({
        "adx": adx.where(price_moved),
        "plus_di": plus_di.where(price_moved),
        "minus_di": minus_di.where(price_moved),
    })


# ---------------------------------------------------------------------------------------------
# Parabolic SAR
# ---------------------------------------------------------------------------------------------

def _follow_parabolic_sar(
    highs: list[float], lows: list[float], rounding_sizes: list[float], step: float, maximum: float, starts_rising: bool
):
    """
    Gives, day by day from the second day, the state (sar, trend_is_rising, extreme_price,
    steps_taken) for one guess of the first direction. Prices that differ by no more than Yahoo's
    rounding count as equal: they touch the SAR, but they are not a new extreme (decision 55).
    """
    maximum_number_of_steps = math.ceil(round(maximum / step, 9))
    trend_is_rising = starts_rising
    sar = lows[0] if starts_rising else highs[0]
    extreme_price = highs[0] if starts_rising else lows[0]  # best price of the current trend
    steps_taken = 1

    for day in range(1, len(highs)):
        day_before_previous = max(day - 2, 0)
        # The SAR moves towards the extreme price, faster as the trend makes new extremes.
        sar += min(steps_taken * step, maximum) * (extreme_price - sar)

        if trend_is_rising:
            # It may never be above the lows of the two previous days.
            sar = min(sar, lows[day - 1], lows[day_before_previous])
            if lows[day] <= sar + rounding_sizes[day]:  # the price touched it: the trend turns
                trend_is_rising = False
                sar = max(extreme_price, highs[day - 1], highs[day])
                extreme_price = lows[day]
                steps_taken = 1
            elif highs[day] > extreme_price + rounding_sizes[day]:
                extreme_price = highs[day]
                steps_taken = min(steps_taken + 1, maximum_number_of_steps)
        else:
            # Mirror image: it may never be below the highs of the two previous days.
            sar = max(sar, highs[day - 1], highs[day_before_previous])
            if highs[day] >= sar - rounding_sizes[day]:
                trend_is_rising = True
                sar = min(extreme_price, lows[day - 1], lows[day])
                extreme_price = highs[day]
                steps_taken = 1
            elif lows[day] < extreme_price - rounding_sizes[day]:
                extreme_price = lows[day]
                steps_taken = min(steps_taken + 1, maximum_number_of_steps)
        yield sar, trend_is_rising, extreme_price, steps_taken


def parabolic_stop_and_reverse(ticker_bars: pd.DataFrame, step: float, maximum: float) -> pd.Series:
    """
    The first direction is a guess, so both guesses are followed and the SAR is blank until they
    agree (decision 48). They must agree on the whole state, not only on the value: with equal
    values but a different speed they would separate again.
    """
    highs = ticker_bars["adjusted_high"].tolist()
    lows = ticker_bars["adjusted_low"].tolist()
    rounding_sizes = largest_rounding_difference(ticker_bars).tolist()
    sar_values = [float("nan")] * len(highs)
    if len(highs) < 2:
        return pd.Series(sar_values, index=ticker_bars.index, dtype="float64")

    rising_guess = _follow_parabolic_sar(highs, lows, rounding_sizes, step, maximum, starts_rising=True)
    falling_guess = _follow_parabolic_sar(highs, lows, rounding_sizes, step, maximum, starts_rising=False)

    # Phase 1: follow both guesses until their states are the same.
    day = 0
    for rising_state, falling_state in zip(rising_guess, falling_guess):
        day += 1
        same_trend = rising_state[1:] == falling_state[1:]
        if same_trend and math.isclose(rising_state[0], falling_state[0], rel_tol=1e-9):
            sar_values[day] = rising_state[0]
            # Phase 2: from here on both are identical, so one is enough.
            for later_day, later_state in enumerate(rising_guess, start=day + 1):
                sar_values[later_day] = later_state[0]
            break
    return pd.Series(sar_values, index=ticker_bars.index, dtype="float64")


# ---------------------------------------------------------------------------------------------
# Ichimoku
# ---------------------------------------------------------------------------------------------

def ichimoku_lines(
    ticker_bars: pd.DataFrame, conversion_length: int, base_length: int, span_b_length: int
) -> pd.DataFrame:
    """
    Conversion, base and span B: the middle between the highest high and the lowest low of their
    window. Span A: the average of conversion and base. Stored on the day they are calculated.
    """
    def middle_of_range(length_in_days: int) -> pd.Series:
        highest_high = ticker_bars["adjusted_high"].rolling(length_in_days).max()
        lowest_low = ticker_bars["adjusted_low"].rolling(length_in_days).min()
        return (highest_high + lowest_low) / 2

    conversion = middle_of_range(conversion_length)
    base = middle_of_range(base_length)
    return pd.DataFrame({
        "conversion": conversion,
        "base": base,
        "span_a": (conversion + base) / 2,
        "span_b": middle_of_range(span_b_length),
    })


# ---------------------------------------------------------------------------------------------
# All trend columns together
# ---------------------------------------------------------------------------------------------

def _decimal_setting_in_column_name(setting: float) -> str:
    """0.02 becomes '002' (a point is not practical in a column name)."""
    return f"{setting:.2f}".replace(".", "")


def _trend_column_names(trend_settings: dict) -> dict[str, dict[str, str]]:
    """The stored name of each output of MACD, ADX, Parabolic SAR and Ichimoku."""
    macd_setting = "_".join(
        str(trend_settings[name]) for name in ["macd_fast_length", "macd_slow_length", "macd_signal_length"]
    )
    adx_length = trend_settings["average_directional_index_length"]
    sar_setting = "_".join(
        _decimal_setting_in_column_name(trend_settings[name])
        for name in ["parabolic_sar_step", "parabolic_sar_maximum"]
    )
    conversion_length = trend_settings["ichimoku_conversion_length"]
    base_length = trend_settings["ichimoku_base_length"]
    span_b_length = trend_settings["ichimoku_span_b_length"]
    return {
        "macd": {
            "line": f"macd_line_{macd_setting}",
            "signal": f"macd_signal_{macd_setting}",
            "histogram": f"macd_histogram_{macd_setting}",
            "line_percent": f"macd_line_{macd_setting}_percent",
            "signal_percent": f"macd_signal_{macd_setting}_percent",
            "histogram_percent": f"macd_histogram_{macd_setting}_percent",
        },
        "adx": {
            "adx": f"adx_{adx_length}",
            "plus_di": f"plus_di_{adx_length}",
            "minus_di": f"minus_di_{adx_length}",
        },
        "parabolic_sar": {"sar": f"parabolic_sar_{sar_setting}"},
        "ichimoku": {
            "conversion": f"ichimoku_conversion_{conversion_length}",
            "base": f"ichimoku_base_{base_length}",
            "span_a": f"ichimoku_span_a_{conversion_length}_{base_length}",
            "span_b": f"ichimoku_span_b_{span_b_length}",
        },
    }


def calculate_trend_indicators(ticker_bars: pd.DataFrame, indicator_settings: dict) -> pd.DataFrame:
    """All trend columns of one ticker, with exactly the same rows as ticker_bars."""
    trend_settings = indicator_settings["trend"]
    maximum_weight = indicator_settings["maximum_weight_of_starting_value"]
    column_names = _trend_column_names(trend_settings)
    adjusted_close = ticker_bars["adjusted_close"]

    moving_averages = {
        f"sma_{length}": simple_moving_average(adjusted_close, length)
        for length in trend_settings["simple_moving_average_lengths"]
    } | {
        f"ema_{length}": exponential_moving_average(adjusted_close, length, maximum_weight)
        for length in trend_settings["exponential_moving_average_lengths"]
    }
    macd = moving_average_convergence_divergence(
        adjusted_close, trend_settings["macd_fast_length"], trend_settings["macd_slow_length"],
        trend_settings["macd_signal_length"], maximum_weight,
    )
    adx = average_directional_index(
        ticker_bars, trend_settings["average_directional_index_length"], maximum_weight
    )
    parabolic_sar = parabolic_stop_and_reverse(
        ticker_bars, trend_settings["parabolic_sar_step"], trend_settings["parabolic_sar_maximum"]
    )
    ichimoku = ichimoku_lines(
        ticker_bars, trend_settings["ichimoku_conversion_length"],
        trend_settings["ichimoku_base_length"], trend_settings["ichimoku_span_b_length"],
    )
    return pd.concat([
        ticker_bars[["ticker", "session_date"]],
        pd.DataFrame(moving_averages),
        macd.rename(columns=column_names["macd"]),
        adx.rename(columns=column_names["adx"]),
        parabolic_sar.rename(column_names["parabolic_sar"]["sar"]),
        ichimoku.rename(columns=column_names["ichimoku"]),
    ], axis="columns")


def describe_trend_indicators(indicator_settings: dict) -> list[dict]:
    """
    One row per trend column, in the order of the table. warm_up_in_days = how many of the
    ticker's first available days have no value; blank when it is not the same for every ticker.
    """
    trend_settings = indicator_settings["trend"]
    maximum_weight = indicator_settings["maximum_weight_of_starting_value"]
    column_names = _trend_column_names(trend_settings)
    descriptions = []

    def add_description(
        column_name: str, indicator_name: str, settings: str, unit: str,
        warm_up_in_days: int | None, warm_up_rule: str,
    ) -> None:
        descriptions.append({
            "column_name": column_name,
            "indicator_name": indicator_name,
            "indicator_group": "trend",
            "settings": settings,
            "unit": unit,
            "price_basis": "dividend-adjusted",
            "warm_up_in_days": warm_up_in_days,
            "warm_up_rule": warm_up_rule,
        })

    def ema_warm_up(length: int) -> int:
        return days_until_starting_value_is_negligible(weight_of_newest_value_in_ema(length), maximum_weight)

    full_window_rule = "blank until the window is full"
    memory_rule = f"blank until the starting value weighs less than {maximum_weight:.0%}"

    for length in trend_settings["simple_moving_average_lengths"]:
        add_description(f"sma_{length}", "Simple moving average", f"length {length}", "price",
                        length - 1, full_window_rule)
    for length in trend_settings["exponential_moving_average_lengths"]:
        add_description(f"ema_{length}", "Exponential moving average", f"length {length}", "price",
                        ema_warm_up(length), memory_rule)

    # MACD: the line waits for its slower EMA, the signal then waits for its own warm-up.
    fast, slow, signal = (trend_settings[f"macd_{part}_length"] for part in ["fast", "slow", "signal"])
    line_warm_up = max(ema_warm_up(fast), ema_warm_up(slow))
    signal_warm_up = line_warm_up + ema_warm_up(signal)
    for output_name, column_name in column_names["macd"].items():
        is_line = output_name.startswith("line")
        add_description(
            column_name, "MACD " + output_name.removesuffix("_percent"),
            f"fast {fast}, slow {slow}, signal {signal}",
            "% of adjusted close" if output_name.endswith("_percent") else "price",
            line_warm_up if is_line else signal_warm_up,
            memory_rule if is_line else f"{memory_rule}, after the MACD line has started",
        )

    # ADX: starts on the second day; ADX then waits for +DI and -DI.
    length = trend_settings["average_directional_index_length"]
    wilder_warm_up = days_until_starting_value_is_negligible(
        weight_of_newest_value_in_wilder_average(length), maximum_weight
    )
    frozen_rule = "longer if the price has not moved since the ticker's first day"
    for output_name, indicator_name in [("adx", "ADX"), ("plus_di", "+DI"), ("minus_di", "-DI")]:
        is_adx = output_name == "adx"
        add_description(
            column_names["adx"][output_name], indicator_name, f"length {length}", "index 0 to 100",
            1 + (2 if is_adx else 1) * wilder_warm_up,
            f"{memory_rule}{', after +DI and -DI have started' if is_adx else ''}; {frozen_rule}",
        )

    add_description(
        column_names["parabolic_sar"]["sar"], "Parabolic SAR",
        f"step {trend_settings['parabolic_sar_step']:.2f}, maximum {trend_settings['parabolic_sar_maximum']:.2f}",
        "price", None, "blank until the rising and the falling first guess give the same result",
    )

    # Ichimoku.
    conversion_length, base_length, span_b_length = (
        trend_settings[f"ichimoku_{part}_length"] for part in ["conversion", "base", "span_b"]
    )
    for output_name, indicator_name, settings, longest_window in [
        ("conversion", "Ichimoku conversion line", f"length {conversion_length}", conversion_length),
        ("base", "Ichimoku base line", f"length {base_length}", base_length),
        ("span_a", "Ichimoku span A", f"conversion {conversion_length}, base {base_length}",
         max(conversion_length, base_length)),
        ("span_b", "Ichimoku span B", f"length {span_b_length}", span_b_length),
    ]:
        add_description(column_names["ichimoku"][output_name], indicator_name, settings, "price",
                        longest_window - 1, full_window_rule)
    return descriptions
