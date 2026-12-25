"""
Tests of src/indicators/volume.py: numbers worked out by hand, and MFI against a formula written here.
Equal prices are tested on purpose: they are where rounding can decide the result (decision 51).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.common.settings import load_project_settings
from src.indicators.volume import (
    accumulation_distribution,
    average_volume,
    calculate_volume_indicators,
    chaikin_money_flow,
    describe_volume_indicators,
    money_flow_index,
    on_balance_volume,
)
from tests.made_up_dividends import add_adjusted_prices_to_made_up_bars

indicator_settings = load_project_settings()["indicators"]


def make_ticker_bars(highs, lows, closes, volumes, adjustment_factor=1.0) -> pd.DataFrame:
    closes = np.asarray(closes, dtype=float)
    return add_adjusted_prices_to_made_up_bars(pd.DataFrame({
        "ticker": "AAA",
        "session_date": pd.bdate_range("2015-01-01", periods=len(closes)),
        "high": np.asarray(highs, dtype=float),
        "low": np.asarray(lows, dtype=float),
        "close": closes,
        "adj_close": closes * adjustment_factor,
        "volume": np.asarray(volumes, dtype="int64"),
    }))


def made_up_prices_in_steps(adj_close_wobble: float) -> pd.DataFrame:
    """600 days with prices in steps of 0.25 (many equal prices), one dividend and a wobbling adj_close."""
    random_numbers = np.random.default_rng(31)
    closes = 40 + 0.25 * random_numbers.integers(-6, 7, 600)
    highs = closes + 0.25 * random_numbers.integers(0, 3, 600)
    lows = closes - 0.25 * random_numbers.integers(0, 3, 600)
    volumes = random_numbers.integers(0, 5, 600) * 1000
    wobble = 1 + random_numbers.uniform(-adj_close_wobble, adj_close_wobble, 600)
    return make_ticker_bars(highs, lows, closes, volumes, np.where(np.arange(600) < 300, 0.9, 1.0) * wobble)


@pytest.fixture(scope="module")
def step_prices() -> pd.DataFrame:
    return made_up_prices_in_steps(adj_close_wobble=0)


# ----- OBV --------------------------------------------------------------------------------------

def test_obv_by_hand():
    # Up +200, equal 0, down -400, up +500, starting with 100.
    closes = [10, 11, 11, 9, 12]
    obv = on_balance_volume(make_ticker_bars(closes, closes, closes, [100, 200, 300, 400, 500]))
    assert obv.tolist() == [100, 300, 300, -100, 400]


def test_obv_does_not_move_on_a_frozen_day_with_a_dividend():
    prices = [10, 10, 10]
    bars = make_ticker_bars(prices, prices, prices, [100, 200, 300], adjustment_factor=[0.9, 1.0, 1.0])
    assert bars["adjusted_close"].tolist() == [9, 10, 10]  # the dividend moves only the adjusted close
    assert on_balance_volume(bars).tolist() == [100, 100, 100]


@pytest.mark.parametrize("rounding_error", [-1e-7, 0, 1e-7])
def test_obv_does_not_move_when_the_price_falls_by_exactly_the_dividend(rounding_error):
    """20 to 19.8 with a dividend of 0.2: unchanged, whichever way Yahoo rounded the factor. Then up."""
    bars = make_ticker_bars(
        highs=[21, 21, 21], lows=[19, 19, 19], closes=[20, 19.8, 20], volumes=[100, 200, 300],
        adjustment_factor=[0.99 * (1 + rounding_error), 1.0, 1.0],
    )
    assert on_balance_volume(bars).tolist() == [100, 100, 400]


# ----- Accumulation/Distribution and Chaikin -----------------------------------------------------

def test_accumulation_distribution_and_chaikin_by_hand():
    """
    Day 1: close at the high: +100. Day 2: at the low: -200. Day 3: in the middle: 0.
    Day 4: high = low: 0. Day 5: three quarters up: +0.5 x 400 = +200.
    Chaikin over 2 days: (100 - 200) / 300; (-200 + 0) / 500; 0 / 350; (0 + 200) / 450.
    """
    bars = make_ticker_bars(
        highs=[12, 12, 12, 10, 14], lows=[8, 8, 8, 10, 10], closes=[12, 8, 10, 10, 13],
        volumes=[100, 200, 300, 50, 400], adjustment_factor=0.5,
    )
    assert accumulation_distribution(bars).tolist() == pytest.approx([100, -100, -100, -100, 100])
    np.testing.assert_allclose(chaikin_money_flow(bars, 2), [np.nan, -1 / 3, -0.4, 0, 4 / 9], atol=1e-12)


def test_chaikin_is_blank_only_when_the_whole_window_has_no_volume():
    bars = make_ticker_bars([12] * 5, [8] * 5, [12] * 5, volumes=[100, 0, 0, 0, 100])
    assert chaikin_money_flow(bars, 2).isna().tolist() == [True, False, True, True, False]


# ----- MFI --------------------------------------------------------------------------------------

def expected_money_flow_index(bars: pd.DataFrame, length: int) -> np.ndarray:
    """Our own formula, on the stored prices in whole steps of 0.25, so that ties are exact."""
    steps = np.rint((bars["high"] + bars["low"] + bars["close"]).to_numpy() * 4)
    factor = (bars["adjusted_close"] / bars["close"]).to_numpy()
    direction = np.sign(np.diff(steps * factor, prepend=np.nan))
    same_factor = np.isclose(factor, np.roll(factor, 1), rtol=1e-9)
    direction = np.where(same_factor, np.sign(np.diff(steps, prepend=np.nan)), direction)
    money = steps * factor * bars["volume"].to_numpy()
    expected = np.full(len(bars), np.nan)
    for day in range(length, len(bars)):
        window = slice(day - length + 1, day + 1)
        money_up = money[window][direction[window] > 0].sum()
        money_down = money[window][direction[window] < 0].sum()
        if money_up + money_down > 0:
            expected[day] = 100 * money_up / (money_up + money_down)
    return expected


@pytest.mark.parametrize("adj_close_wobble", [0, 1e-6])
def test_mfi_equals_our_own_formula_even_when_adj_close_is_rounded(adj_close_wobble):
    bars = made_up_prices_in_steps(adj_close_wobble)
    np.testing.assert_allclose(money_flow_index(bars, 14), expected_money_flow_index(bars, 14), rtol=1e-5, atol=1e-6)


def test_mfi_is_blank_when_frozen_or_when_no_money_flowed():
    rising = np.arange(100.0, 120.0)
    # Days 20 to 39 are frozen at 119 with volume; days 40 to 59 move without volume.
    closes = np.concatenate([rising, np.full(20, 119.0), rising])
    volumes = [100] * 40 + [0] * 20
    mfi = money_flow_index(make_ticker_bars(closes, closes, closes, volumes), 14)
    assert (mfi.iloc[14:20] == 100).all()                  # only rising days: 100 is valid
    first_frozen_window = 32                               # days 19 to 32 all traded at 119
    assert mfi.iloc[20:first_frozen_window].notna().all()
    assert mfi.iloc[first_frozen_window:].isna().all()     # frozen first, then no volume


# ----- Average volume ---------------------------------------------------------------------------

def test_average_volume_includes_days_without_volume():
    bars = make_ticker_bars([10] * 4, [9] * 4, [10] * 4, volumes=[100, 0, 200, 0])
    np.testing.assert_allclose(average_volume(bars, 2), [np.nan, 50, 100, 100])


# ----- Rounding, warm-up, descriptions, no future data ------------------------------------------

def test_the_rounding_of_adj_close_does_not_change_any_value(step_prices):
    clean = calculate_volume_indicators(step_prices, indicator_settings)
    rounded = calculate_volume_indicators(made_up_prices_in_steps(adj_close_wobble=1e-6), indicator_settings)
    for column_name in clean.columns[2:]:
        np.testing.assert_allclose(rounded[column_name], clean[column_name], rtol=1e-5, atol=1e-4, err_msg=column_name)


def test_described_warm_up_is_the_real_number_of_blank_days(step_prices):
    volume_table = calculate_volume_indicators(step_prices, indicator_settings)
    descriptions = describe_volume_indicators(indicator_settings)
    assert [row["column_name"] for row in descriptions] == volume_table.columns[2:].tolist()
    warm_up_per_column = {row["column_name"]: row["warm_up_in_days"] for row in descriptions}
    assert warm_up_per_column == {
        "obv": 0, "accumulation_distribution": 0, "mfi_14": 14, "chaikin_money_flow_20": 19, "average_volume_20": 19,
    }
    for column_name, warm_up_in_days in warm_up_per_column.items():
        values = volume_table[column_name]
        assert values.iloc[:warm_up_in_days].isna().all(), column_name
        assert values.iloc[warm_up_in_days:].notna().all(), column_name


def test_values_do_not_use_future_days(step_prices):
    all_days = calculate_volume_indicators(step_prices, indicator_settings)
    fewer_days = calculate_volume_indicators(step_prices.iloc[:400], indicator_settings)
    pd.testing.assert_frame_equal(fewer_days, all_days.iloc[:400])


def test_a_very_short_history():
    for number_of_days in [1, 2, 3]:
        prices = [10.0, 11.0, 12.0][:number_of_days]
        bars = make_ticker_bars(prices, prices, prices, [100] * number_of_days)
        result = calculate_volume_indicators(bars, indicator_settings)
        assert result["obv"].tolist() == [100, 200, 300][:number_of_days]
        assert result[["mfi_14", "chaikin_money_flow_20", "average_volume_20"]].isna().all(axis=None)
