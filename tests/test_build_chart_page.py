"""Tests of src/viz/build_chart_page.py: the text of the page. How it behaves is checked in a browser."""

from __future__ import annotations

import json
import re
from dataclasses import replace

import pandas as pd
import pytest

from src.common.settings import load_project_settings
from src.viz.build_chart_page import company_as_json, fill_page_template, values_as_compact_json
from src.viz.chart_data import ChartData

one_swing_high = pd.DataFrame({
    "swing_type": ["high"], "price": [101.5],
    "peak_date": pd.to_datetime(["2026-11-02"]), "confirmation_date": pd.to_datetime(["2026-11-03"]),
})
two_dividends = pd.DataFrame({
    "ex_date": pd.to_datetime(["2026-11-01", "2026-11-03"]), "amount": [0.5, 0.25],
    "percent_of_previous_close": [None, 0.249692],
})
one_known_issue = pd.DataFrame({
    "ticker": ["AAA"], "issue_type": ["unreliable_period"], "start_date": [pd.NaT],
    "end_date": pd.to_datetime(["2026-11-02"]), "note": ["Made-up note."],
})


def made_up_company(ticker: str = "AAA", name: str = "Made-up Inc.") -> ChartData:
    daily = pd.DataFrame({
        "session_date": pd.to_datetime(["2026-11-02", "2026-11-03"]),
        "close": [100.123456789, 0.000123456789], "sma_50": [None, 99.5], "volume": [123456789, 0],
    })
    cloud = pd.DataFrame({
        "drawn_date": pd.to_datetime(["2026-11-02", "2026-11-03", "2026-11-04"]),
        "span_a": [None, 98.0, 99.0], "span_b": [None, None, 97.5], "is_future": [False, False, True],
    })
    return ChartData(ticker, name, daily, ichimoku_cloud=cloud, dividends=two_dividends, swing_points=one_swing_high)


def test_values_keep_six_digits_and_blanks_become_null():
    text = values_as_compact_json(pd.Series([1234.56789, float("nan"), -0.5, 7_400_000_000.0]))
    assert json.loads(text) == [1234.57, None, -0.5, 7_400_000_000]


def test_company_json_can_be_read_back():
    company = json.loads(company_as_json(made_up_company(), one_known_issue))
    assert company == {
        "ticker": "AAA", "name": "Made-up Inc.", "dates": ["2026-11-02", "2026-11-03"],
        "columns": {"close": [100.123, 0.000123457], "sma_50": [None, 99.5], "volume": [123457000, 0]},
        # 1 Nov has no prices, so its dividend is drawn on the next available day.
        "dividends": {"days": [0, 1], "amounts": [0.5, 0.25], "percents": [None, 0.249692]},
        "ichimoku_cloud": {"future_dates": ["2026-11-04"], "span_a": [None, 98, 99], "span_b": [None, None, 97.5]},
        "swing_points": {
            "high": {"prices": [101.5], "days": [0], "confirmation_days": [1]},
            "low": {"prices": [], "days": [], "confirmation_days": []},
        },
        "known_issues": [{"type": "unreliable_period", "first_day": 0, "last_day": 0, "note": "Made-up note."}],
    }


def test_stops_when_a_dividend_is_later_than_the_last_price():
    company = made_up_company()
    company = replace(company, daily=company.daily.iloc[:1])
    with pytest.raises(ValueError, match="later than the last day"):
        company_as_json(company, one_known_issue)


def test_stops_when_the_cloud_has_other_days_than_the_prices():
    company = made_up_company()
    company = replace(company, ichimoku_cloud=company.ichimoku_cloud.iloc[1:])
    with pytest.raises(ValueError, match="do not have the same days"):
        company_as_json(company, one_known_issue)


def test_stops_when_a_swing_is_on_a_day_without_prices():
    company = made_up_company()
    company = replace(company, swing_points=one_swing_high.assign(peak_date=pd.Timestamp("2026-10-30")))
    with pytest.raises(ValueError, match="swing point is on a day without prices"):
        company_as_json(company, one_known_issue)


def test_a_name_cannot_end_the_script_element():
    text = company_as_json(made_up_company(name="Odd </script> name"), one_known_issue)
    assert "</" not in text and json.loads(text)["name"] == "Odd </script> name"


def test_page_holds_every_company_and_loads_nothing_from_the_internet():
    settings = load_project_settings()
    page = fill_page_template([made_up_company("AAA"), made_up_company("BBB")], one_known_issue, settings)
    assert not re.search(r"__[A-Z]+_[A-Z]+__\s*</script>", page)
    assert 'id="company-AAA"' in page and 'id="company-BBB"' in page
    assert not re.search(r"<(script|link|img)[^>]*\b(src|href)=", page[: page.index("<script>")])
    embedded_settings = json.loads(re.search(r'id="page-settings">(.*?)</script>', page, re.S).group(1))
    assert [company["ticker"] for company in embedded_settings["companies"]] == ["AAA", "BBB"]
    assert embedded_settings["data_source_name"] == "yfinance"
    assert embedded_settings["years_shown_at_opening"] == settings["visualisation"]["years_shown_at_opening"]


def test_stops_when_the_template_lost_a_placeholder(monkeypatch, tmp_path):
    broken_template = tmp_path / "page_template.html"
    broken_template.write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr("src.viz.build_chart_page.page_template_path", broken_template)
    with pytest.raises(ValueError, match="must appear exactly once"):
        fill_page_template([made_up_company()], one_known_issue, load_project_settings())
