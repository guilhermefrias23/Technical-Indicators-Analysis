"""Shared by the indicator tests: adjusted prices for made-up bars."""

from __future__ import annotations

import pandas as pd

from src.indicators.price_basis import add_adjusted_prices


def add_adjusted_prices_to_made_up_bars(ticker_bars: pd.DataFrame) -> pd.DataFrame:
    """Treats every visible change of adj_close / close as a dividend on that day."""
    adjustment_factor = ticker_bars["adj_close"] / ticker_bars["close"]
    factor_changed = adjustment_factor.pct_change().abs() > 0.00001
    ex_dividend_dates = pd.DatetimeIndex(ticker_bars.loc[factor_changed, "session_date"])
    return add_adjusted_prices(ticker_bars, ex_dividend_dates, maximum_deviation_of_adjustment_factor=0.00001)
