"""
Tests of src/indicators/volatility.py.

Bollinger and ATR come from TA-Lib, so they are compared with short formulas written here.
Keltner and historical volatility are compared with numbers worked out by hand.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.common.settings import load_project_settings
from src.indicators.volatility import (
    average_true_range,
    bollinger_bands,
    calculate_volatility_indicators,
    describe_volatility_indicators,
    historical_volatility,
    keltner_channels,
)
from tests.made_up_dividends import add_adjusted_prices_to_made_up_bars

indicator_settings = load_project_settings()["indicators"]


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
    """600 made-up days, with a dividend adjustment on the first half."""
    random_numbers = np.random.default_rng(23)
    closes = 100 * np.exp(np.cumsum(random_numbers.normal(0.0003, 0.015, 600)))
    highs = closes * (1 + random_numbers.uniform(0, 0.02, 600))
    lows = closes * (1 - random_numbers.uniform(0, 0.02, 600))
    return make_ticker_bars(highs, lows, closes, np.where(np.arange(600) < 300, 0.98, 1.0))


@pytest.fixture(scope="module")
def bars_with_frozen_days(random_ticker_bars) -> pd.DataFrame:
    """Frozen from day 300 to 349 (50 days); a dividend moves only the adjusted price on day 321."""
    bars = random_ticker_bars[["ticker", "session_date", "high", "low", "close", "adj_close"]].copy()
    bars.loc[300:349, ["high", "low", "close", "adj_close"]] = 100.0  # .loc includes both ends
    bars.loc[300:320, "adj_close"] = 99.0
    return add_adjusted_prices_to_made_up_bars(bars)


# ----- Bollinger --------------------------------------------------------------------------------

def test_bollinger_equals_our_own_formula(random_ticker_bars):
    window = random_ticker_bars["adjusted_close"].rolling(20)
    middle, deviation = window.mean(), window.std(ddof=0)
    bollinger = bollinger_bands(random_ticker_bars, 20, 2)
    np.testing.assert_allclose(bollinger["upper"], middle + 2 * deviation, rtol=1e-9)
    np.testing.assert_allclose(bollinger["lower"], middle - 2 * deviation, rtol=1e-9)
    np.testing.assert_allclose(bollinger["width_percent"], 400 * deviation / middle, rtol=1e-8)
    expected_percent_b = (random_ticker_bars["adjusted_close"] - middle) / (4 * deviation) + 0.5
    np.testing.assert_allclose(bollinger["percent_b"], expected_percent_b, rtol=1e-8, atol=1e-8)


def test_percent_b_is_blank_while_the_whole_window_is_frozen_even_with_a_dividend(bars_with_frozen_days):
    bollinger = bollinger_bands(bars_with_frozen_days, 20, 2)
    blank_days = bollinger.index[bollinger["percent_b"].isna()]
    assert blank_days[blank_days > 100].tolist() == list(range(319, 350))
    assert bollinger[["upper", "lower", "width_percent"]].iloc[19:].notna().all(axis=None)
    assert bollinger["width_percent"].loc[330] > 0  # the dividend of day 321 is in the window
    assert bollinger["width_percent"].loc[345] == pytest.approx(0, abs=1e-6)


def test_percent_b_is_blank_when_only_the_close_is_unchanged():
    """Each day has a range, so the price is not frozen, but the bands have no width."""
    bars = make_ticker_bars(highs=[11] * 25, lows=[9] * 25, closes=[10] * 25)
    assert bollinger_bands(bars, 20, 2)["percent_b"].isna().all()


# ----- ATR --------------------------------------------------------------------------------------

def test_atr_equals_our_own_formula(random_ticker_bars):
    high, low, close = (
        random_ticker_bars[name].to_numpy() for name in ["adjusted_high", "adjusted_low", "adjusted_close"]
    )
    true_ranges = np.maximum(high[1:], close[:-1]) - np.minimum(low[1:], close[:-1])
    average = true_ranges[:14].mean()
    expected = np.full(len(close), np.nan)
    for position in range(14, len(true_ranges)):
        average += (true_ranges[position] - average) / 14
        expected[position + 1] = average

    atr = average_true_range(random_ticker_bars, 14, 0.01)
    assert atr.isna().sum() == 77
    np.testing.assert_allclose(atr.iloc[77:], expected[77:], rtol=1e-9)


# ----- Keltner ----------------------------------------------------------------------------------

def test_keltner_by_hand():
    """Close always 100, range always 98 to 101: EMA 100, ATR 3, so 100 + 2 x 3 and 100 - 2 x 3."""
    bars = make_ticker_bars(highs=[101] * 60, lows=[98] * 60, closes=[100] * 60)
    keltner = keltner_channels(bars, 20, 10, 2, 0.01)
    assert keltner["upper"].iloc[54:].tolist() == pytest.approx([106] * 6)
    assert keltner["lower"].iloc[54:].tolist() == pytest.approx([94] * 6)
    assert keltner.iloc[:54].isna().all(axis=None)


# ----- Historical volatility --------------------------------------------------------------------

def test_historical_volatility_by_hand():
    """
    Log returns +0.1, -0.1, -0.1. Over 2 days (dividing by N - 1 = 1):
      (+0.1, -0.1): standard deviation 0.141421; x square root of 252 (15.874508) x 100 = 224.4994
      (-0.1, -0.1): no difference between the two, so 0.
    """
    closes = 100 * np.exp([0.0, 0.1, 0.0, -0.1])
    volatility = historical_volatility(make_ticker_bars(closes, closes, closes), 2, 252)
    assert volatility.isna().tolist() == [True, True, False, False]
    assert volatility.iloc[2:].tolist() == pytest.approx([224.4994, 0], abs=1e-4)


def test_historical_volatility_is_exactly_zero_on_an_unchanged_price(bars_with_frozen_days):
    """Day 321 has the dividend; days 342 to 349 have 21 returns of zero."""
    volatility = historical_volatility(bars_with_frozen_days, 21, 252)
    assert (volatility.loc[342:349] == 0).all()
    assert volatility.loc[341] > 0 and volatility.loc[350] > 0


# ----- Warm-up, descriptions, no future data ----------------------------------------------------

def test_described_warm_up_is_the_real_number_of_blank_days(random_ticker_bars):
    volatility = calculate_volatility_indicators(random_ticker_bars, indicator_settings)
    descriptions = describe_volatility_indicators(indicator_settings)
    assert [row["column_name"] for row in descriptions] == volatility.columns[2:].tolist()
    warm_up_per_column = {row["column_name"]: row["warm_up_in_days"] for row in descriptions}
    assert warm_up_per_column == {
        "bollinger_upper_20_2": 19, "bollinger_lower_20_2": 19,
        "bollinger_width_20_2_percent": 19, "bollinger_percent_b_20_2": 19,
        "atr_14": 77, "atr_14_percent": 77,
        "keltner_upper_20_10_2": 54, "keltner_lower_20_10_2": 54,
        "historical_volatility_21": 21, "historical_volatility_252": 252,
    }
    for column_name, warm_up_in_days in warm_up_per_column.items():
        values = volatility[column_name]
        assert values.iloc[:warm_up_in_days].isna().all(), column_name
        assert values.iloc[warm_up_in_days:].notna().all(), column_name


def test_values_do_not_use_future_days(random_ticker_bars):
    all_days = calculate_volatility_indicators(random_ticker_bars, indicator_settings)
    fewer_days = calculate_volatility_indicators(random_ticker_bars.iloc[:400], indicator_settings)
    pd.testing.assert_frame_equal(fewer_days, all_days.iloc[:400])


def test_a_very_short_history_gives_blank_values():
    for number_of_days in [1, 2, 3]:
        prices = [10.0, 11.0, 12.0][:number_of_days]
        result = calculate_volatility_indicators(make_ticker_bars(prices, prices, prices), indicator_settings)
        assert len(result) == number_of_days
        assert result.drop(columns=["ticker", "session_date"]).isna().all(axis=None)
