"""
The exchange trading calendar (decision 19), from pandas_market_calendars.

WHAT THIS MODULE DOES
  - Returns the trading days of the exchange between two dates, as 'YYYY-MM-DD' text,
    so they compare directly with the raw 'session_date' values.

WHAT THIS MODULE DOES NOT DO
  - Decide the exchange or the start date: they come from config/settings.yaml.
"""

from __future__ import annotations

import pandas_market_calendars as market_calendars


def trading_days_as_text(
    exchange_calendar_name: str, start_date_text: str, end_date_text: str
) -> list[str]:
    """Trading days from start to end (both included), sorted, as 'YYYY-MM-DD' text."""
    exchange_calendar = market_calendars.get_calendar(exchange_calendar_name)
    # valid_days() returns midnight timestamps; only the calendar day is kept.
    return [
        trading_day.strftime("%Y-%m-%d")
        for trading_day in exchange_calendar.valid_days(
            start_date=start_date_text, end_date=end_date_text
        )
    ]
