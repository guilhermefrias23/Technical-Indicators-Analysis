"""Tests of src/viz/chart_data.py on small made-up prices, with results worked out by hand."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from src.common.settings import load_project_settings
from src.viz.chart_data import (
    ChartTables,
    ChartTablesNotUsable,
    build_dividend_table,
    build_ichimoku_cloud,
    load_chart_tables,
    next_trading_days,
    prepare_chart_data,
    sort_indicator_columns,
)


def describe(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    """rows: (column_name, unit, price_basis), as in dim_indicator."""
    return pd.DataFrame(rows, columns=["column_name", "unit", "price_basis"])


def test_only_dividend_adjusted_prices_are_converted_and_percent_versions_win():
    drawn, to_convert = sort_indicator_columns(describe([
        ("sma_2", "price", "dividend-adjusted"),
        ("atr_14", "price", "dividend-adjusted"),
        ("atr_14_percent", "% of adjusted close", "dividend-adjusted"),
        ("rsi_14", "index 0 to 100", "dividend-adjusted"),
        ("support", "price", "stored prices, split-adjusted only"),
    ]))
    assert drawn == ["sma_2", "atr_14_percent", "rsi_14", "support"]
    assert to_convert == ["sma_2"]


def test_next_trading_days_skip_weekends_and_holidays():
    days = next_trading_days("NYSE", pd.Timestamp("2026-12-24"), 5)
    # 25 Dec and 1 Jan are holidays; 26, 27 Dec and 2, 3 Jan are weekends.
    assert days.strftime("%Y-%m-%d").tolist() == ["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04"]


def test_cloud_uses_the_factor_of_the_day_where_it_is_drawn():
    dates = pd.Series(pd.to_datetime(["2026-11-02", "2026-11-03", "2026-11-04"]))
    cloud = build_ichimoku_cloud(
        adjusted_span_a=pd.Series([10.0, 20.0, 30.0]),
        adjusted_span_b=pd.Series([None, 40.0, 50.0], dtype="float64"),
        adjustment_factor=pd.Series([0.5, 0.8, 1.0]),
        session_dates=dates,
        future_trading_days=pd.DatetimeIndex(["2026-11-05"]),
    )
    # Shifted by one day: 10 is drawn on day 2 (factor 0.8), 20 on day 3 (1.0), 30 on the future day (1.0).
    assert cloud["span_a"].isna().tolist() == [True, False, False, False]
    assert cloud["span_a"].tolist()[1:] == pytest.approx([12.5, 20.0, 30.0])
    assert cloud["span_b"].isna().tolist() == [True, True, False, False]
    assert cloud["is_future"].tolist() == [False, False, False, True]
    assert cloud["drawn_date"].iloc[-1] == pd.Timestamp("2026-11-05")


def test_dividend_size_uses_the_last_close_before_the_ex_date():
    bars = pd.DataFrame({
        "session_date": pd.to_datetime(["2026-11-02", "2026-11-03", "2026-11-05"]), "close": [100.0, 50.0, 49.0],
    })
    actions = pd.DataFrame({
        "ex_date": pd.to_datetime(["2026-11-05", "2026-11-04", "2026-11-03", "2026-11-02"]),
        "action_type": ["dividend", "dividend", "split", "dividend"],
        "value": [1.0, 5.0, 2.0, 3.0],
    })
    dividends = build_dividend_table(actions, bars)
    assert dividends["amount"].tolist() == [3.0, 5.0, 1.0]
    # The first day has no earlier close; 4 Nov has no bar, so both others use the close of 3 Nov.
    assert pd.isna(dividends["percent_of_previous_close"].iloc[0])
    assert dividends["percent_of_previous_close"].tolist()[1:] == pytest.approx([10.0, 2.0])


def made_up_tables() -> ChartTables:
    """30 days at 100, then a dividend of 2 on day 31 and 29 days at 98: adjusted, the price never moves."""
    dates = pd.bdate_range("2026-01-05", periods=60)
    close = [100.0] * 30 + [98.0] * 30
    keys = pd.DataFrame({"ticker": "AAA", "session_date": dates})
    bars = keys.assign(open=close, high=close, low=close, close=close, adj_close=98.0, volume=1000)
    indicators = keys.assign(
        sma_2=98.0, ichimoku_span_a_9_26=98.0, ichimoku_span_b_52=98.0, rsi_14=60.0, support=95.0,
    )
    return ChartTables(
        fact_bars=bars,
        corporate_actions=pd.DataFrame(
            {"ticker": ["AAA"], "ex_date": [dates[30]], "action_type": ["dividend"], "value": [2.0]}
        ),
        instruments=pd.DataFrame({"symbol": ["AAA"], "name": ["Made-up Inc."]}),
        indicators=indicators,
        swing_points=pd.DataFrame(
            {"ticker": ["AAA"], "swing_type": ["low"], "price": [95.0], "peak_date": [dates[3]], "confirmation_date": [dates[13]]}
        ),
        dim_indicator=describe([
            ("sma_2", "price", "dividend-adjusted"),
            ("ichimoku_span_a_9_26", "price", "dividend-adjusted"),
            ("ichimoku_span_b_52", "price", "dividend-adjusted"),
            ("rsi_14", "index 0 to 100", "dividend-adjusted"),
            ("support", "price", "stored prices, split-adjusted only"),
        ]),
        snapshot_id="20260401",
    )


def test_converted_lines_follow_the_quoted_price_through_a_dividend():
    tables = made_up_tables()
    chart_data = prepare_chart_data(tables, "AAA", load_project_settings())
    daily, cloud = chart_data.daily, chart_data.ichimoku_cloud
    # Nothing really happened, so every converted line must sit exactly on the quoted price.
    assert daily["sma_2"].tolist() == pytest.approx(daily["close"].tolist())
    assert daily["ichimoku_lagging_line"].iloc[:34].tolist() == pytest.approx(daily["close"].iloc[:34].tolist())
    assert daily["ichimoku_lagging_line"].iloc[34:].isna().all()
    assert cloud["span_a"].iloc[26:60].tolist() == pytest.approx(daily["close"].iloc[26:].tolist())
    assert cloud["span_a"].iloc[60:].tolist() == pytest.approx([98.0] * 26)
    # Everything else is drawn as stored.
    assert daily["rsi_14"].eq(60.0).all() and daily["support"].eq(95.0).all()
    assert chart_data.dividends["percent_of_previous_close"].tolist() == pytest.approx([2.0])
    # The unshifted edges cannot be drawn by mistake, and the stored tables are not changed.
    assert "ichimoku_span_a_9_26" not in daily.columns
    assert tables.indicators["sma_2"].eq(98.0).all()


def test_stops_when_marts_and_curated_do_not_belong_together(tmp_path):
    (tmp_path / "_curated_manifest.json").write_text(json.dumps({"run_id": "new", "snapshot_id": "1"}))
    (tmp_path / "_marts_manifest.json").write_text(json.dumps({"curated_run_id": "old"}))
    with pytest.raises(ChartTablesNotUsable, match="Run build_marts first"):
        load_chart_tables(tmp_path, tmp_path, load_project_settings(), ["AAA"])


def test_visualisation_settings_are_consistent():
    visualisation = load_project_settings()["visualisation"]
    assert visualisation["opening_ticker"] in visualisation["published_tickers"]
    assert len(set(visualisation["published_tickers"])) == len(visualisation["published_tickers"])
