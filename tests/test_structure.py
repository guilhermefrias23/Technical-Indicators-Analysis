"""
Tests of src/indicators/structure.py: numbers worked out by hand, a slow day-by-day version
written here, and a check that no past value changes when later days are added.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.common.settings import load_project_settings
from src.indicators.structure import (
    calculate_structure_indicators,
    describe_structure_indicators,
    distance_from_level,
    find_swing_points,
    high_and_low_of_calendar_weeks,
    support_and_resistance,
)

indicator_settings = load_project_settings()["indicators"]


def make_ticker_bars(highs, lows=None, closes=None, dates=None) -> pd.DataFrame:
    highs = np.asarray(highs, dtype=float)
    lows = highs - 1 if lows is None else np.asarray(lows, dtype=float)
    return pd.DataFrame({
        "ticker": "AAA",
        "session_date": pd.bdate_range("2015-01-01", periods=len(highs)) if dates is None else pd.to_datetime(dates),
        "high": highs,
        "low": lows,
        "close": (highs + lows) / 2 if closes is None else np.asarray(closes, dtype=float),
    })


def swing_rows(ticker_bars: pd.DataFrame, days_on_each_side: int = 2) -> list[tuple]:
    """The swings as (type, price, row of the peak, row of the confirmation)."""
    row_of_date = {date: row for row, date in enumerate(ticker_bars["session_date"])}
    return [
        (swing.swing_type, swing.price, row_of_date[swing.peak_date], row_of_date[swing.confirmation_date])
        for swing in find_swing_points(ticker_bars, days_on_each_side).itertuples()
    ]


@pytest.fixture(scope="module")
def step_prices() -> pd.DataFrame:
    """900 days in steps of 0.5 (many equal prices), with a frozen stretch and missing days."""
    random_numbers = np.random.default_rng(37)
    closes = 60 + 0.5 * random_numbers.integers(-2, 3, 900).cumsum()
    highs = closes + 0.5 * random_numbers.integers(0, 3, 900)
    lows = closes - 0.5 * random_numbers.integers(0, 3, 900)
    highs[400:440] = lows[400:440] = closes[400:440] = closes[399] + 20
    ticker_bars = make_ticker_bars(highs, lows, closes)
    return ticker_bars.drop(index=range(600, 630)).reset_index(drop=True)


# ----- Swing points -----------------------------------------------------------------------------

def test_swing_high_and_low_by_hand():
    assert swing_rows(make_ticker_bars([5, 6, 9, 7, 6, 8, 9.5])) == [("high", 9, 2, 4), ("low", 5, 4, 6)]


def test_a_swing_is_missing_until_it_is_confirmed():
    assert swing_rows(make_ticker_bars([5, 6, 9, 7])) == []
    assert swing_rows(make_ticker_bars([5, 6, 9, 7, 6])) == [("high", 9, 2, 4)]


def test_the_first_of_equal_highs_counts():
    assert swing_rows(make_ticker_bars([5, 6, 9, 9, 6, 5.5, 5])) == [("high", 9, 2, 4)]


def test_a_jump_followed_by_a_frozen_price_is_no_swing():
    prices = [5, 6, 9, 9, 9, 9, 9]
    assert swing_rows(make_ticker_bars(prices, prices, prices)) == []
    # The same going down.
    prices = [9, 8, 5, 5, 5, 5, 5]
    assert swing_rows(make_ticker_bars(prices, prices, prices)) == []


def test_a_repeated_high_is_a_swing_when_the_rest_of_the_price_moves():
    ticker_bars = make_ticker_bars([5, 6, 9, 9, 9], lows=[4, 5, 8, 7, 8])
    assert swing_rows(ticker_bars) == [("high", 9, 2, 4)]


def test_swings_count_available_days_not_calendar_days():
    dates = ["2020-01-02", "2020-01-03", "2020-01-06", "2020-03-02", "2020-03-03"]
    swing = find_swing_points(make_ticker_bars([5, 6, 9, 7, 6], dates=dates), 2).iloc[0]
    assert (swing["peak_date"], swing["confirmation_date"]) == (pd.Timestamp("2020-01-06"), pd.Timestamp("2020-03-03"))


# ----- 52-week high and low ---------------------------------------------------------------------

def test_calendar_window_by_hand():
    # One week = 7 calendar days, today included. The 9 Jan window starts on 3 Jan.
    dates = ["2020-01-02", "2020-01-03", "2020-01-08", "2020-01-09", "2020-01-10"]
    ticker_bars = make_ticker_bars([20, 15, 11, 12, 13], lows=[1, 9, 8, 10, 11], dates=dates)
    high_and_low = high_and_low_of_calendar_weeks(ticker_bars, 1)
    assert high_and_low["highest"].isna().tolist() == [True, True, True, False, False]
    assert high_and_low.loc[3:, "highest"].tolist() == [15, 13]
    assert high_and_low.loc[3:, "lowest"].tolist() == [8, 8]


def test_distance_by_hand():
    distances = distance_from_level(pd.Series([90.0, 100.0, 120.0]), pd.Series([100.0, 100.0, 100.0]))
    assert distances.tolist() == pytest.approx([-10, 0, 20])


# ----- Support and resistance -------------------------------------------------------------------

def test_support_by_hand():
    swing_points = pd.DataFrame({
        "swing_type": ["low", "low"], "price": [10.0, 12.0],
        "confirmation_date": pd.to_datetime(["2015-01-02", "2015-01-06"]),
    })
    # Rows: before any swing; first level confirmed today; same; second level confirmed today;
    # close equal to the second level (does not count); below both; back above both.
    closes = [15, 15, 11, 13, 12, 9, 14]
    levels = support_and_resistance(make_ticker_bars(closes, closes, closes), swing_points)
    assert levels["support"].fillna(-1).tolist() == [-1, 10, 10, 12, 10, -1, 12]
    assert levels["resistance"].isna().all()


def test_resistance_by_hand():
    swing_points = pd.DataFrame({
        "swing_type": ["high", "high"], "price": [20.0, 16.0],
        "confirmation_date": pd.to_datetime(["2015-01-01", "2015-01-05"]),
    })
    # The most recent level is used although it changes sides; above both there is none.
    closes = [15, 15, 15, 16, 18, 21, 15]
    levels = support_and_resistance(make_ticker_bars(closes, closes, closes), swing_points)
    assert levels["resistance"].fillna(-1).tolist() == [20, 20, 16, 20, 20, -1, 16]


# ----- All columns ------------------------------------------------------------------------------

def test_all_columns_against_a_slow_day_by_day_version(step_prices):
    result = calculate_structure_indicators(step_prices, indicator_settings)
    dates, highs, lows, closes = (step_prices[name].tolist() for name in ["session_date", "high", "low", "close"])
    for today in range(len(dates)):
        expected = {name: None for name in result.columns[2:]}
        if (dates[today] - dates[0]).days >= 364:
            in_window = [day for day in range(today + 1) if (dates[today] - dates[day]).days < 364]
            expected["high_52_weeks"] = max(highs[day] for day in in_window)
            expected["low_52_weeks"] = min(lows[day] for day in in_window)
            expected["distance_from_high_52_weeks"] = (closes[today] / expected["high_52_weeks"] - 1) * 100
            expected["distance_from_low_52_weeks"] = (closes[today] / expected["low_52_weeks"] - 1) * 100
        # Look back from the most recent day whose 10 following days are known today.
        for peak in range(today - 10, 9, -1):
            before, after = range(peak - 10, peak), range(peak + 1, peak + 11)
            if (expected["support"] is None and lows[peak] < closes[today]
                    and all(lows[day] > lows[peak] for day in before) and all(lows[day] >= lows[peak] for day in after)
                    and any(highs[day] != lows[peak] for day in after)):
                expected["support"] = lows[peak]
            if (expected["resistance"] is None and highs[peak] > closes[today]
                    and all(highs[day] < highs[peak] for day in before) and all(highs[day] <= highs[peak] for day in after)
                    and any(lows[day] != highs[peak] for day in after)):
                expected["resistance"] = highs[peak]
        for column_name, expected_value in expected.items():
            value = result.loc[today, column_name]
            assert pd.isna(value) if expected_value is None else value == pytest.approx(expected_value), (today, column_name)


@pytest.mark.parametrize("number_of_days", [25, 300, 420, 445, 601, 700])
def test_later_days_never_change_past_values(step_prices, number_of_days):
    full_history = calculate_structure_indicators(step_prices, indicator_settings)
    cut_history = calculate_structure_indicators(step_prices.iloc[:number_of_days], indicator_settings)
    pd.testing.assert_frame_equal(cut_history, full_history.iloc[:number_of_days])

    # The swings known on the last day of the cut history are the ones confirmed by then.
    all_swings = find_swing_points(step_prices, 10)
    known_swings = all_swings[all_swings["confirmation_date"] <= step_prices.loc[number_of_days - 1, "session_date"]]
    pd.testing.assert_frame_equal(
        find_swing_points(step_prices.iloc[:number_of_days], 10), known_swings.reset_index(drop=True)
    )


def test_descriptions_match_the_columns(step_prices):
    result = calculate_structure_indicators(step_prices, indicator_settings)
    descriptions = describe_structure_indicators(indicator_settings)
    assert [description["column_name"] for description in descriptions] == result.columns[2:].tolist()
    assert result[["ticker", "session_date"]].equals(step_prices[["ticker", "session_date"]])
