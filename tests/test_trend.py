"""
Tests of src/indicators/trend.py and averages.py.

TA-Lib is the independent check (tests only, decision 47). It starts its averages differently, so
values are compared loosely on the first day we show and strictly once the start has no effect.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import talib

from src.common.settings import load_project_settings
from src.indicators.averages import average_with_memory, days_until_starting_value_is_negligible
from src.indicators.trend import (
    average_directional_index,
    calculate_trend_indicators,
    describe_trend_indicators,
    ichimoku_lines,
    parabolic_stop_and_reverse,
)
from tests.made_up_dividends import add_adjusted_prices_to_made_up_bars

indicator_settings = load_project_settings()["indicators"]
day_from_which_the_start_has_no_effect = 900


def make_ticker_bars(highs, lows, closes, adjustment_factor=1.0) -> pd.DataFrame:
    closes = np.asarray(closes, dtype=float)
    return add_adjusted_prices_to_made_up_bars(pd.DataFrame({
        "ticker": "AAA",
        "session_date": pd.bdate_range("2015-01-01", periods=len(closes)),
        "high": np.asarray(highs, dtype=float),
        "low": np.asarray(lows, dtype=float),
        "close": closes,
        "adj_close": closes * adjustment_factor,
    }))


@pytest.fixture(scope="module")
def random_ticker_bars() -> pd.DataFrame:
    """1,500 made-up days, with a dividend adjustment on the first half."""
    random_numbers = np.random.default_rng(7)
    closes = 100 * np.exp(np.cumsum(random_numbers.normal(0.0003, 0.015, 1500)))
    highs = closes * (1 + random_numbers.uniform(0, 0.02, 1500))
    lows = closes * (1 - random_numbers.uniform(0, 0.02, 1500))
    adjustment_factor = np.where(np.arange(1500) < 750, 0.98, 1.0)
    return make_ticker_bars(highs, lows, closes, adjustment_factor)


@pytest.fixture(scope="module")
def trend(random_ticker_bars) -> pd.DataFrame:
    return calculate_trend_indicators(random_ticker_bars, indicator_settings)


@pytest.fixture(scope="module")
def talib_values(random_ticker_bars) -> dict[str, np.ndarray]:
    high, low, close = (
        random_ticker_bars[name].to_numpy() for name in ["adjusted_high", "adjusted_low", "adjusted_close"]
    )
    macd_line, macd_signal, macd_histogram = talib.MACD(close, 12, 26, 9)
    return {
        "sma_20": talib.SMA(close, 20), "sma_50": talib.SMA(close, 50), "sma_200": talib.SMA(close, 200),
        "ema_20": talib.EMA(close, 20), "ema_50": talib.EMA(close, 50),
        "macd_line_12_26_9": macd_line, "macd_signal_12_26_9": macd_signal,
        "macd_histogram_12_26_9": macd_histogram,
        "adx_14": talib.ADX(high, low, close, 14),
        "plus_di_14": talib.PLUS_DI(high, low, close, 14),
        "minus_di_14": talib.MINUS_DI(high, low, close, 14),
        "parabolic_sar_002_020": talib.SAR(high, low, 0.02, 0.20),
    }


# ----- Against TA-Lib --------------------------------------------------------------------------

@pytest.mark.parametrize("column_name", [
    "sma_20", "sma_50", "sma_200", "ema_20", "ema_50", "macd_line_12_26_9", "macd_signal_12_26_9",
    "macd_histogram_12_26_9", "adx_14", "plus_di_14", "minus_di_14", "parabolic_sar_002_020",
])
def test_equals_talib_once_the_start_has_no_effect(trend, talib_values, column_name):
    start = day_from_which_the_start_has_no_effect
    np.testing.assert_allclose(
        trend[column_name].to_numpy()[start:], talib_values[column_name][start:], rtol=1e-8, atol=1e-8
    )


@pytest.mark.parametrize("column_name, largest_difference", [
    ("ema_20", 1.0), ("ema_50", 1.0), ("macd_line_12_26_9", 0.2), ("macd_signal_12_26_9", 0.2),
    ("adx_14", 2.0), ("plus_di_14", 2.0), ("minus_di_14", 2.0), ("parabolic_sar_002_020", 1e-8),
])
def test_is_close_to_talib_on_the_first_day_shown(trend, talib_values, column_name, largest_difference):
    first_day_shown = trend[column_name].first_valid_index()
    assert abs(trend.loc[first_day_shown, column_name] - talib_values[column_name][first_day_shown]) < largest_difference


# ----- Warm-up and descriptions -----------------------------------------------------------------

def test_warm_up_lengths_follow_the_one_percent_rule():
    ema_lengths = {9: 21, 12: 28, 20: 47, 26: 60, 50: 116, 200: 461}
    for length, expected_days in ema_lengths.items():
        assert days_until_starting_value_is_negligible(2 / (length + 1), 0.01) == expected_days
    assert days_until_starting_value_is_negligible(1 / 14, 0.01) == 63


def test_described_warm_up_is_the_real_number_of_blank_days(trend):
    descriptions = describe_trend_indicators(indicator_settings)
    assert [row["column_name"] for row in descriptions] == trend.columns[2:].tolist()
    assert len(descriptions) == 19
    for row in descriptions:
        values = trend[row["column_name"]]
        blank_days = int(values.isna().sum())
        assert values.iloc[blank_days:].notna().all(), row["column_name"]  # blanks only at the start
        if row["column_name"].startswith("parabolic_sar"):
            assert row["warm_up_in_days"] is None
        else:
            assert blank_days == row["warm_up_in_days"], row["column_name"]


def test_values_do_not_use_future_days(random_ticker_bars, trend):
    trend_without_the_last_days = calculate_trend_indicators(random_ticker_bars.iloc[:1000], indicator_settings)
    pd.testing.assert_frame_equal(trend_without_the_last_days, trend.iloc[:1000])


def test_a_very_short_history_gives_blank_values():
    for number_of_days in [1, 2, 3]:
        prices = [10.0, 11.0, 12.0][:number_of_days]
        result = calculate_trend_indicators(make_ticker_bars(prices, prices, prices), indicator_settings)
        assert len(result) == number_of_days
        assert result.drop(columns=["ticker", "session_date", "parabolic_sar_002_020"]).isna().all(axis=None)


def test_average_with_memory_by_hand():
    # Weight 0.5, start 10: 10, 15, 22.5, 11.25. The start weighs 0.5, 0.25, then 0.125 (< 0.2).
    result = average_with_memory(pd.Series([np.nan, 10, 20, 30, 0.0]), 0.5, 0.2)
    assert result.isna().tolist() == [True, True, True, True, False]
    assert result.iloc[-1] == 11.25


# ----- MACD in % --------------------------------------------------------------------------------

def test_macd_percent_is_relative_to_the_adjusted_close(trend, random_ticker_bars):
    expected = 100 * trend["macd_line_12_26_9"] / random_ticker_bars["adj_close"]
    pd.testing.assert_series_equal(trend["macd_line_12_26_9_percent"], expected, check_names=False)


# ----- ADX on frozen prices ---------------------------------------------------------------------

def test_adx_is_blank_only_while_the_whole_window_is_frozen(random_ticker_bars):
    """Frozen from day 500 to 539 (40 days), with a dividend inside: only the stored prices count."""
    bars = random_ticker_bars[["ticker", "session_date", "high", "low", "close", "adj_close"]].copy()
    frozen_days = slice(500, 539)  # .loc includes both ends
    bars.loc[frozen_days, ["high", "low", "close", "adj_close"]] = 100.0
    bars.loc[slice(500, 520), "adj_close"] = 99.0
    adx = average_directional_index(add_adjusted_prices_to_made_up_bars(bars), 14, 0.01)
    for column_name in ["adx", "plus_di", "minus_di"]:
        blank_days = adx.index[adx[column_name].isna()]
        assert blank_days[blank_days > 200].tolist() == list(range(513, 540))


def test_adx_waits_when_the_price_never_moved_at_the_start(random_ticker_bars):
    moving_part = random_ticker_bars.iloc[:400]
    prices = {
        name: np.concatenate([np.full(200, moving_part["close"].iloc[0]), moving_part[name]])
        for name in ["high", "low", "close"]
    }
    adx = average_directional_index(make_ticker_bars(prices["high"], prices["low"], prices["close"]), 14, 0.01)
    assert adx["adx"].iloc[:200].isna().all() and adx["plus_di"].iloc[:200].isna().all()
    assert adx["adx"].iloc[-100:].notna().all()
    assert adx["adx"].dropna().between(0, 100).all()


# ----- Yahoo's rounding of adj_close --------------------------------------------------------------

def test_the_rounding_of_adj_close_does_not_change_any_value():
    """
    Prices in steps of 0.25, so equal prices and equal moves are common, with adj_close wobbling
    by 0.0001% as Yahoo's does. The indicators must be those of the clean adj_close.
    """
    random_numbers = np.random.default_rng(5)
    closes = 30 + 0.25 * np.cumsum(random_numbers.integers(-1, 2, 1500))
    closes = np.abs(closes - closes.min()) + 10
    highs = closes + 0.25 * random_numbers.integers(0, 3, 1500)
    lows = closes - 0.25 * random_numbers.integers(0, 3, 1500)
    dividend_factor = np.where(np.arange(1500) < 750, 0.8, 0.9)
    wobble = 1 + random_numbers.uniform(-1e-6, 1e-6, 1500)

    clean = calculate_trend_indicators(make_ticker_bars(highs, lows, closes, dividend_factor), indicator_settings)
    rounded = calculate_trend_indicators(
        make_ticker_bars(highs, lows, closes, dividend_factor * wobble), indicator_settings
    )
    for column_name in clean.columns[2:]:
        np.testing.assert_allclose(rounded[column_name], clean[column_name], rtol=1e-5, atol=1e-4, err_msg=column_name)


def test_adx_counts_neither_side_when_both_moves_are_equal():
    """Each day the high rises by 0.1 and the low falls by 0.1: no direction, so +DI and -DI are 0."""
    days = np.arange(100)
    bars = make_ticker_bars(highs=50.3 + 0.1 * days, lows=49.7 - 0.1 * days, closes=[50] * 100, adjustment_factor=0.77)
    adx = average_directional_index(bars, 14, 0.01)
    assert (adx[["plus_di", "minus_di"]].iloc[64:] == 0).all(axis=None)
    assert adx["adx"].isna().all()  # it waits for the first directional movement


def test_adx_counts_neither_side_when_the_moves_are_equal_apart_from_yahoo_rounding():
    """Old split-adjusted prices: moves of 1/448, stored with 6 decimals as Yahoo does."""
    days = np.arange(100)
    bars = make_ticker_bars(
        highs=np.round(0.35 + days / 448, 6), lows=np.round(0.33 - days / 448 / 1000, 6), closes=[0.34] * 100
    )
    assert (average_directional_index(bars, 14, 0.01)["plus_di"].iloc[64:] > 0).all()  # a real move still counts
    bars = make_ticker_bars(
        highs=np.round(0.35 + days / 4480, 6), lows=np.round(0.33 - days / 4480, 6), closes=[0.34] * 100
    )
    adx = average_directional_index(bars, 14, 0.01)
    assert (adx[["plus_di", "minus_di"]].iloc[64:] == 0).all(axis=None)


# ----- Parabolic SAR ----------------------------------------------------------------------------

def test_parabolic_sar_is_the_same_whatever_the_first_guess(random_ticker_bars):
    """Turning the prices upside down swaps the two first guesses: the SAR must be the mirror image."""
    upside_down = random_ticker_bars.assign(
        adjusted_high=1000 - random_ticker_bars["adjusted_low"],
        adjusted_low=1000 - random_ticker_bars["adjusted_high"],
    )
    normal_sar = parabolic_stop_and_reverse(random_ticker_bars, 0.02, 0.20)
    mirrored_sar = parabolic_stop_and_reverse(upside_down, 0.02, 0.20)
    assert 0 < normal_sar.isna().sum() < 100
    np.testing.assert_allclose(normal_sar, 1000 - mirrored_sar, rtol=1e-9)


def test_parabolic_sar_by_hand():
    """
    Rising guess: SAR 9, 9, then day 3 (low 5) turns it: SAR = highest high 12.
    Falling guess: starts at 10; day 2 (high 12) turns it to rising: SAR = lowest low 9, extreme 12.
      Day 3: 9 + 0.02 x (12 - 9) = 9.06, limited to 9 by the earlier lows; low 5 turns it: SAR = 12.
    Both now fall from 12 with extreme 5, so the SAR starts on day 3.
    Day 4: 12 + 0.02 x (5 - 12) = 11.86, below the earlier highs, so limited to 12. New low 4.
    Day 5: 12 + 0.04 x (4 - 12) = 11.68, above the highs of the two previous days (8 and 7).
    """
    bars = make_ticker_bars(highs=[10, 12, 8, 7, 6], lows=[9, 10, 5, 4, 4.5], closes=[9.5, 11, 6, 5, 5])
    sar = parabolic_stop_and_reverse(bars, 0.02, 0.20)
    assert sar.isna().tolist() == [True, True, False, False, False]
    assert sar.iloc[2:].tolist() == pytest.approx([12, 12, 11.68])


@pytest.mark.parametrize("rounding_error", [-1e-7, 0, 1e-7])
@pytest.mark.parametrize("last_highs, last_lows, expected_last_values", [
    # Day 7 is ex-dividend and its low is again 4, equal to the SAR: it touches, so the trend turns
    # and the SAR becomes the highest high, 13.
    ([12.5], [4], [13]),
    # Day 7 repeats the high of 13: not a new high, so the speed stays at 0.02.
    # Day 9: 4 + 0.02 x (13 - 4) = 4.18 (it would be 4.36 if day 7 had counted as a new high).
    ([13, 12, 12], [6, 7, 7], [4, 4, 4.18]),
])
def test_parabolic_sar_ignores_yahoo_rounding(rounding_error, last_highs, last_lows, expected_last_values):
    """The first five days are those of the test above; day 6 (high 13, low 4) starts a rising trend at 4."""
    factor_before_dividend = 0.99 * (1 + rounding_error)
    highs = [price / 0.99 for price in [10, 12, 8, 7, 6, 13]] + last_highs
    lows = [price / 0.99 for price in [9, 10, 5, 4, 4.5, 4]] + last_lows
    bars = make_ticker_bars(
        highs, lows, closes=lows, adjustment_factor=[factor_before_dividend] * 6 + [1.0] * len(last_highs)
    )
    sar = parabolic_stop_and_reverse(bars, 0.02, 0.20)
    assert sar.iloc[5:].tolist() == pytest.approx([4] + expected_last_values, rel=1e-5)


# ----- Ichimoku ---------------------------------------------------------------------------------

def test_ichimoku_by_hand():
    """Windows of 2, 3 and 4 days. Prices are adjusted by 0.5, so the lines are half the stored prices."""
    bars = make_ticker_bars(
        highs=[10, 14, 12, 20, 16], lows=[8, 10, 6, 12, 14], closes=[9, 12, 10, 18, 15], adjustment_factor=0.5
    )
    lines = 2 * ichimoku_lines(bars, conversion_length=2, base_length=3, span_b_length=4)
    blank = np.nan
    np.testing.assert_allclose(lines["conversion"], [blank, 11, 10, 13, 16])    # (14+8)/2, (14+6)/2, (20+6)/2, (20+12)/2
    np.testing.assert_allclose(lines["base"], [blank, blank, 10, 13, 13])       # (14+6)/2, (20+6)/2, (20+6)/2
    np.testing.assert_allclose(lines["span_a"], [blank, blank, 10, 13, 14.5])   # average of the two lines above
    np.testing.assert_allclose(lines["span_b"], [blank, blank, blank, 13, 13])  # (20+6)/2, (20+6)/2
