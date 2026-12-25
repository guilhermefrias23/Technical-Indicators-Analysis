"""Tests of src/indicators/price_basis.py on small made-up prices."""

from __future__ import annotations

import pandas as pd
import pytest

from src.indicators.price_basis import add_adjusted_prices, find_frozen_days, find_frozen_windows


def bars(rows: list[tuple[float, float, float, float]]) -> pd.DataFrame:
    """rows: (high, low, close, adj_close) per day."""
    return pd.DataFrame(rows, columns=["high", "low", "close", "adj_close"])


def test_adjusted_prices_scale_high_and_low_by_adj_close_over_close():
    ticker_bars = bars([(11.0, 9.0, 10.0, 5.0), (12.0, 10.0, 11.0, 11.0)])
    adjusted = add_adjusted_prices(ticker_bars)
    assert adjusted["adjusted_high"].tolist() == pytest.approx([5.5, 12.0])
    assert adjusted["adjusted_low"].tolist() == pytest.approx([4.5, 10.0])
    assert adjusted["adjusted_close"].tolist() == [5.0, 11.0]
    # The input table is not changed.
    assert "adjusted_high" not in ticker_bars.columns


def test_frozen_day_needs_no_range_and_an_unchanged_close():
    ticker_bars = bars([
        (10.0, 10.0, 10.0, 9.0),   # first day: nothing to compare with
        (10.0, 10.0, 10.0, 9.0),   # frozen
        (11.0, 11.0, 11.0, 9.9),   # no range, but the close moved
        (12.0, 10.0, 11.0, 9.9),   # same close, but there was a range
    ])
    assert find_frozen_days(ticker_bars).tolist() == [False, True, False, False]


def test_a_dividend_does_not_hide_a_frozen_price():
    # adj_close moves because of a dividend; the stored price does not (decision 34).
    ticker_bars = bars([(10.0, 10.0, 10.0, 9.0), (10.0, 10.0, 10.0, 9.5), (10.0, 10.0, 10.0, 10.0)])
    assert find_frozen_days(ticker_bars).tolist() == [False, True, True]
    assert find_frozen_windows(ticker_bars, 3).tolist() == [False, False, True]


def test_frozen_window_needs_every_day_at_the_same_price():
    frozen, moved = (10.0, 10.0, 10.0, 10.0), (10.5, 10.0, 10.0, 10.0)
    ticker_bars = bars([frozen, frozen, frozen, moved, frozen, frozen, frozen])
    assert find_frozen_windows(ticker_bars, 3).tolist() == [False, False, True, False, False, False, True]
