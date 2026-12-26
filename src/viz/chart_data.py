"""
Chart data: everything one company's chart needs, on the scale it is drawn on (build step 1 of phase 4).

WHAT THIS MODULE DOES, IN ORDER
  1. load_chart_tables: checks that the marts were built from the current curated layer, then reads
     the rows of the requested tickers from data/curated/ and data/marts/ (decision 56).
  2. prepare_chart_data: for ONE ticker, returns a ChartData object with four tables:
       daily          one row per available day: quoted prices, volume, adjusted close, adjustment
                      factor and every indicator that is drawn
       ichimoku_cloud the two edges of the cloud on the day they are DRAWN, future days included
       dividends      ex-date, amount, and size in % of the previous close (decision 72)
       swing_points   the confirmed swings, with quoted prices

RULES
  - The chart shows quoted prices (split-adjusted). Indicators that are a dividend-adjusted PRICE are
    divided by the adjustment factor of the day where they are drawn. Nothing else is converted
    (decision 56). Which columns those are is read from dim_indicator, not from a list kept here.
  - The factor comes from price_basis.add_adjusted_prices, the one used to build the indicators.
  - Indicators that also exist in % of the price are drawn in % only, so their price version is
    left out: MACD and ATR (decision 57).
  - Always the full history. The dates on screen only filter what is shown (decision 40).

WHAT THIS MODULE DOES NOT DO
  - Draw anything, write files, or change the stored tables.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.common.paths import curated_manifest_file_name, marts_manifest_file_name
from src.common.trading_calendar import trading_days_as_text
from src.indicators.price_basis import add_adjusted_prices

# The indicator tables of the marts layer, as named in config/settings.yaml (section 'marts').
indicator_table_names = [
    "indicators_trend", "indicators_momentum", "indicators_volatility", "indicators_volume", "indicators_structure",
]


class ChartTablesNotUsable(Exception):
    """The curated and marts layers do not belong together, or a ticker is missing. Nothing is drawn."""


@dataclass
class ChartTables:
    """The stored rows of the requested tickers, exactly as they are in curated and marts."""
    fact_bars: pd.DataFrame
    corporate_actions: pd.DataFrame
    instruments: pd.DataFrame
    indicators: pd.DataFrame
    swing_points: pd.DataFrame
    dim_indicator: pd.DataFrame
    snapshot_id: str


@dataclass
class ChartData:
    """What the chart of one ticker draws. Prices are quoted prices (split-adjusted)."""
    ticker: str
    company_name: str
    daily: pd.DataFrame
    ichimoku_cloud: pd.DataFrame
    dividends: pd.DataFrame
    swing_points: pd.DataFrame


# ---------------------------------------------------------------------------------------------
# Step 1: reading the stored tables
# ---------------------------------------------------------------------------------------------

def load_chart_tables(
    curated_input_folder: Path, marts_input_folder: Path, project_settings: dict, tickers: list[str]
) -> ChartTables:
    """Reads only the rows of the requested tickers. Stops if curated and marts do not match."""
    curated_manifest = json.loads((curated_input_folder / curated_manifest_file_name).read_text(encoding="utf-8"))
    marts_manifest = json.loads((marts_input_folder / marts_manifest_file_name).read_text(encoding="utf-8"))
    if marts_manifest["curated_run_id"] != curated_manifest["run_id"]:
        raise ChartTablesNotUsable(
            f"The marts were built from curated run {marts_manifest['curated_run_id']}, "
            f"but curated is now run {curated_manifest['run_id']}. Run build_marts first."
        )

    curated_settings, marts_settings = project_settings["curated"], project_settings["marts"]

    def read_rows_of_tickers(folder: Path, file_name: str, date_columns: list[str]) -> pd.DataFrame:
        table = pd.read_parquet(folder / file_name, filters=[("ticker", "in", tickers)])
        for date_column in date_columns:
            table[date_column] = pd.to_datetime(table[date_column])
        return table

    fact_bars = read_rows_of_tickers(curated_input_folder, curated_settings["fact_bars_file_name"], ["session_date"])
    tickers_without_bars = sorted(set(tickers) - set(fact_bars["ticker"]))
    if tickers_without_bars:
        raise ChartTablesNotUsable(f"No prices in fact_bars for: {', '.join(tickers_without_bars)}")

    # One table with every indicator. The rows of each group must be exactly the rows of fact_bars.
    indicators = fact_bars[["ticker", "session_date"]]
    for table_name in indicator_table_names:
        one_group = read_rows_of_tickers(
            marts_input_folder, marts_settings[f"{table_name}_file_name"], ["session_date"]
        )
        indicators = indicators.merge(one_group, on=["ticker", "session_date"], how="inner", validate="1:1")
        if not len(indicators) == len(one_group) == len(fact_bars):
            raise ChartTablesNotUsable(f"{table_name} does not have the same days as fact_bars")

    return ChartTables(
        fact_bars=fact_bars,
        corporate_actions=read_rows_of_tickers(
            curated_input_folder, curated_settings["fact_corporate_actions_file_name"], ["ex_date"]
        ),
        instruments=pd.read_parquet(curated_input_folder / curated_settings["dim_instrument_file_name"]),
        indicators=indicators,
        swing_points=read_rows_of_tickers(
            marts_input_folder, marts_settings["swing_points_file_name"], ["peak_date", "confirmation_date"]
        ),
        dim_indicator=pd.read_parquet(marts_input_folder / marts_settings["dim_indicator_file_name"]),
        snapshot_id=curated_manifest["snapshot_id"],
    )


# ---------------------------------------------------------------------------------------------
# Step 2: preparing one ticker
# ---------------------------------------------------------------------------------------------

def sort_indicator_columns(dim_indicator: pd.DataFrame) -> tuple[list[str], list[str]]:
    """
    Returns (columns that are drawn, columns that must be converted to quoted prices).
    A column with a '<name>_percent' version is not drawn: the chart uses the % one (decision 57).
    """
    all_columns = set(dim_indicator["column_name"])
    drawn = dim_indicator[~(dim_indicator["column_name"] + "_percent").isin(all_columns)]
    is_adjusted_price = (drawn["unit"] == "price") & (drawn["price_basis"] == "dividend-adjusted")
    return drawn["column_name"].tolist(), drawn.loc[is_adjusted_price, "column_name"].tolist()


def next_trading_days(exchange_calendar_name: str, last_session_date: pd.Timestamp, number_of_days: int) -> pd.DatetimeIndex:
    """The first number_of_days trading days after the last session (decision 68)."""
    # Two calendar days per trading day, plus two weeks, always covers weekends and holidays.
    search_end = last_session_date + pd.Timedelta(days=2 * number_of_days + 14)
    trading_days = trading_days_as_text(
        exchange_calendar_name, f"{last_session_date + pd.Timedelta(days=1):%Y-%m-%d}", f"{search_end:%Y-%m-%d}"
    )
    return pd.DatetimeIndex(trading_days[:number_of_days])


def build_ichimoku_cloud(
    adjusted_span_a: pd.Series,
    adjusted_span_b: pd.Series,
    adjustment_factor: pd.Series,
    session_dates: pd.Series,
    future_trading_days: pd.DatetimeIndex,
) -> pd.DataFrame:
    """
    The cloud on the days where it is drawn: drawn_date, span_a, span_b, is_future.
    The shift is the number of future days given, counted in the ticker's own available days.
    Each value uses the factor of the day where it is drawn; future days use the latest one.
    """
    days_drawn_ahead = len(future_trading_days)
    drawn_dates = pd.DatetimeIndex(session_dates).append(future_trading_days)
    # Row i of the drawn table shows the value calculated days_drawn_ahead rows earlier.
    factor_of_drawing_day = adjustment_factor.reset_index(drop=True).reindex(range(len(drawn_dates))).ffill()

    def value_on_drawing_day(adjusted_values: pd.Series) -> pd.Series:
        shifted = adjusted_values.reset_index(drop=True).reindex(range(len(drawn_dates))).shift(days_drawn_ahead)
        return shifted / factor_of_drawing_day

    return pd.DataFrame({
        "drawn_date": drawn_dates,
        "span_a": value_on_drawing_day(adjusted_span_a),
        "span_b": value_on_drawing_day(adjusted_span_b),
        "is_future": [False] * len(session_dates) + [True] * days_drawn_ahead,
    })


def build_dividend_table(ticker_actions: pd.DataFrame, ticker_bars: pd.DataFrame) -> pd.DataFrame:
    """
    One row per dividend: ex_date, amount, percent_of_previous_close. The previous close is the
    last available one before the ex-date; blank if the ticker has no earlier bar.
    """
    dividends = ticker_actions[ticker_actions["action_type"] == "dividend"].sort_values("ex_date")
    previous_close = pd.merge_asof(
        dividends[["ex_date"]], ticker_bars[["session_date", "close"]],
        left_on="ex_date", right_on="session_date", allow_exact_matches=False,
    )["close"]
    return pd.DataFrame({
        "ex_date": dividends["ex_date"].to_numpy(),
        "amount": dividends["value"].to_numpy(),
        "percent_of_previous_close": 100 * dividends["value"].to_numpy() / previous_close.to_numpy(),
    })


def prepare_chart_data(chart_tables: ChartTables, ticker: str, project_settings: dict) -> ChartData:
    """Everything the chart of one ticker draws, over its full history."""
    indicator_settings = project_settings["indicators"]

    def rows_of_ticker(table: pd.DataFrame, date_column: str) -> pd.DataFrame:
        return table[table["ticker"] == ticker].sort_values(date_column, ignore_index=True)

    ticker_bars = rows_of_ticker(chart_tables.fact_bars, "session_date")
    ticker_indicators = rows_of_ticker(chart_tables.indicators, "session_date")
    ticker_actions = rows_of_ticker(chart_tables.corporate_actions, "ex_date")

    # The adjustment factor, exactly as it was used to build the indicators (decision 51).
    ex_dividend_dates = pd.DatetimeIndex(ticker_actions.loc[ticker_actions["action_type"] == "dividend", "ex_date"])
    adjusted_bars = add_adjusted_prices(
        ticker_bars, ex_dividend_dates, indicator_settings["maximum_deviation_of_adjustment_factor"]
    )
    adjustment_factor = adjusted_bars["adjusted_close"] / adjusted_bars["close"]

    # Every drawn indicator; the ones that are dividend-adjusted prices become quoted prices.
    drawn_columns, columns_to_convert = sort_indicator_columns(chart_tables.dim_indicator)
    drawn_indicators = ticker_indicators[drawn_columns].copy()
    drawn_indicators[columns_to_convert] = drawn_indicators[columns_to_convert].div(adjustment_factor, axis="index")

    # The cloud and the lagging line are drawn on other days than the one they are calculated on,
    # so they start again from the stored values (decision 56e).
    trend_settings = indicator_settings["trend"]
    span_a_column = f"ichimoku_span_a_{trend_settings['ichimoku_conversion_length']}_{trend_settings['ichimoku_base_length']}"
    span_b_column = f"ichimoku_span_b_{trend_settings['ichimoku_span_b_length']}"
    days_drawn_ahead = trend_settings["ichimoku_days_drawn_ahead"]
    ichimoku_cloud = build_ichimoku_cloud(
        ticker_indicators[span_a_column], ticker_indicators[span_b_column], adjustment_factor, ticker_bars["session_date"],
        next_trading_days(
            project_settings["calendar"]["exchange_calendar_name"], ticker_bars["session_date"].iloc[-1], days_drawn_ahead
        ),
    )
    lagging_line = adjusted_bars["adjusted_close"].shift(-days_drawn_ahead) / adjustment_factor

    daily = pd.concat([
        ticker_bars[["session_date", "open", "high", "low", "close", "volume"]],
        adjusted_bars["adjusted_close"],
        adjustment_factor.rename("adjustment_factor"),
        # The two unshifted edges are left out, so they cannot be drawn on the wrong day.
        drawn_indicators.drop(columns=[span_a_column, span_b_column]),
        lagging_line.rename("ichimoku_lagging_line"),
    ], axis="columns")

    instruments = chart_tables.instruments
    return ChartData(
        ticker=ticker,
        company_name=instruments.loc[instruments["symbol"] == ticker, "name"].iloc[0],
        daily=daily,
        ichimoku_cloud=ichimoku_cloud,
        dividends=build_dividend_table(ticker_actions, ticker_bars),
        swing_points=rows_of_ticker(chart_tables.swing_points, "peak_date").drop(columns="ticker"),
    )
