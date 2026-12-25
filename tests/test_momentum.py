"""
Tests of src/indicators/momentum.py.

TA-Lib calculates these indicators, so the check goes the other way than for the trend group:
the results are compared with short formulas written here, or with numbers worked out by hand.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.common.settings import load_project_settings
from src.indicators.momentum import (
    calculate_momentum_indicators,
    commodity_channel_index,
    describe_momentum_indicators,
    rate_of_change,
    relative_strength_index,
    slow_stochastic,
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
    random_numbers = np.random.default_rng(11)
    closes = 100 * np.exp(np.cumsum(random_numbers.normal(0.0003, 0.015, 600)))
    highs = closes * (1 + random_numbers.uniform(0, 0.02, 600))
    lows = closes * (1 - random_numbers.uniform(0, 0.02, 600))
    return make_ticker_bars(highs, lows, closes, np.where(np.arange(600) < 300, 0.98, 1.0))


@pytest.fixture(scope="module")
def bars_with_frozen_days(random_ticker_bars) -> pd.DataFrame:
    """Frozen from day 300 to 339 (40 days), with a dividend inside: only the stored prices count."""
    bars = random_ticker_bars[["ticker", "session_date", "high", "low", "close", "adj_close"]].copy()
    bars.loc[300:339, ["high", "low", "close", "adj_close"]] = 100.0  # .loc includes both ends
    bars.loc[300:320, "adj_close"] = 99.0
    return add_adjusted_prices_to_made_up_bars(bars)


def blank_days_after_warm_up(values: pd.Series) -> list[int]:
    blank_days = values.index[values.isna()]
    return blank_days[blank_days > 100].tolist()


# ----- Against short formulas of our own -------------------------------------------------------

@pytest.mark.parametrize("length", [7, 14])
def test_rsi_equals_our_own_formula(random_ticker_bars, length):
    changes = np.diff(random_ticker_bars["adjusted_close"])
    gains, losses = np.clip(changes, 0, None), np.clip(-changes, 0, None)
    average_gain, average_loss = gains[:length].mean(), losses[:length].mean()
    expected = np.full(len(random_ticker_bars), np.nan)
    for position in range(length, len(changes)):
        average_gain += (gains[position] - average_gain) / length
        average_loss += (losses[position] - average_loss) / length
        expected[position + 1] = 100 * average_gain / (average_gain + average_loss)

    rsi = relative_strength_index(random_ticker_bars, length, 0.01)
    shown = rsi.notna().to_numpy()
    assert shown.sum() > 500
    np.testing.assert_allclose(rsi[shown], expected[shown], rtol=1e-9)


def test_stochastic_equals_our_own_formula(random_ticker_bars):
    highest_high = random_ticker_bars["adjusted_high"].rolling(14).max()
    lowest_low = random_ticker_bars["adjusted_low"].rolling(14).min()
    raw_k = 100 * (random_ticker_bars["adjusted_close"] - lowest_low) / (highest_high - lowest_low)
    expected_k = raw_k.rolling(3).mean()
    stochastic = slow_stochastic(random_ticker_bars, 14, 3, 3)
    np.testing.assert_allclose(stochastic["k"].iloc[17:], expected_k.iloc[17:], rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(stochastic["d"].iloc[17:], expected_k.rolling(3).mean().iloc[17:], rtol=1e-9, atol=1e-9)


def test_cci_equals_our_own_formula(random_ticker_bars):
    average_price = random_ticker_bars[["adjusted_high", "adjusted_low", "adjusted_close"]].mean(axis="columns")
    window = average_price.rolling(20)
    usual_distance = window.apply(lambda prices: np.abs(prices - prices.mean()).mean(), raw=True)
    expected = (average_price - window.mean()) / (0.015 * usual_distance)
    cci = commodity_channel_index(random_ticker_bars, 20)
    np.testing.assert_allclose(cci, expected, rtol=1e-8, atol=1e-8)


def test_roc_by_hand():
    # Adjusted closes 5, 6, 3, 9: over 2 days, 3 / 5 = -40% and 9 / 6 = +50%.
    prices = [10, 12, 6, 18]
    roc = rate_of_change(make_ticker_bars(prices, prices, prices, adjustment_factor=0.5), 2)
    np.testing.assert_allclose(roc, [np.nan, np.nan, -40, 50])


# ----- Blanks on frozen prices ------------------------------------------------------------------

def test_rsi_and_cci_are_blank_only_while_the_whole_window_is_frozen(bars_with_frozen_days):
    assert blank_days_after_warm_up(relative_strength_index(bars_with_frozen_days, 7, 0.01)) == list(range(306, 340))
    assert blank_days_after_warm_up(relative_strength_index(bars_with_frozen_days, 14, 0.01)) == list(range(313, 340))
    assert blank_days_after_warm_up(commodity_channel_index(bars_with_frozen_days, 20)) == list(range(319, 340))


def test_stochastic_stays_blank_until_every_value_it_needs_is_clean(bars_with_frozen_days):
    """Raw %K is undefined on days 313 to 339. %K needs 3 raw values, %D needs 3 %K values."""
    stochastic = slow_stochastic(bars_with_frozen_days, 14, 3, 3)
    assert blank_days_after_warm_up(stochastic["k"]) == list(range(313, 342))
    assert blank_days_after_warm_up(stochastic["d"]) == list(range(313, 344))


def test_roc_is_zero_on_frozen_prices(bars_with_frozen_days):
    roc = rate_of_change(bars_with_frozen_days, 5)
    assert (roc.loc[326:339] == 0).all()


def test_cci_is_blank_when_every_day_has_the_same_average_price():
    """Each day has a range, so the price is not frozen, but CCI would be zero divided by zero."""
    bars = make_ticker_bars(highs=[11] * 25 + [15], lows=[9] * 25 + [9], closes=[10] * 25 + [14])
    cci = commodity_channel_index(bars, 20)
    assert cci.iloc[:25].isna().all()
    assert cci.iloc[25] > 0


# ----- Limits, warm-up, descriptions ------------------------------------------------------------

def test_values_of_0_and_100_are_valid_when_the_price_moves_in_one_direction():
    rising = np.arange(100.0, 200.0)
    falling = rising[::-1]
    for closes, expected in [(rising, 100), (falling, 0)]:
        bars = make_ticker_bars(closes, closes, closes)
        rsi = relative_strength_index(bars, 14, 0.01).dropna()
        stochastic = slow_stochastic(bars, 14, 3, 3).dropna()
        np.testing.assert_allclose(rsi, expected, atol=1e-9)
        np.testing.assert_allclose(stochastic, expected, atol=1e-9)
        assert len(rsi) > 0 and stochastic.stack().between(0, 100).all()


def test_described_warm_up_is_the_real_number_of_blank_days(random_ticker_bars):
    momentum = calculate_momentum_indicators(random_ticker_bars, indicator_settings)
    descriptions = describe_momentum_indicators(indicator_settings)
    assert [row["column_name"] for row in descriptions] == momentum.columns[2:].tolist()
    warm_up_per_column = {row["column_name"]: row["warm_up_in_days"] for row in descriptions}
    assert warm_up_per_column == {
        "rsi_7": 37, "rsi_14": 77, "stochastic_k_14_3_3": 17, "stochastic_d_14_3_3": 17,
        "cci_20": 19, "roc_21": 21, "roc_63": 63, "roc_252": 252,
    }
    for column_name, warm_up_in_days in warm_up_per_column.items():
        values = momentum[column_name]
        assert values.iloc[:warm_up_in_days].isna().all(), column_name
        assert values.iloc[warm_up_in_days:].notna().all(), column_name


def test_values_do_not_use_future_days(random_ticker_bars):
    all_days = calculate_momentum_indicators(random_ticker_bars, indicator_settings)
    fewer_days = calculate_momentum_indicators(random_ticker_bars.iloc[:400], indicator_settings)
    pd.testing.assert_frame_equal(fewer_days, all_days.iloc[:400])


def test_a_very_short_history_gives_blank_values():
    for number_of_days in [1, 2, 3]:
        prices = [10.0, 11.0, 12.0][:number_of_days]
        result = calculate_momentum_indicators(make_ticker_bars(prices, prices, prices), indicator_settings)
        assert len(result) == number_of_days
        assert result.drop(columns=["ticker", "session_date"]).isna().all(axis=None)
