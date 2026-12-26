"""
Chart page: builds the published HTML page in reports/ (phase 4, decisions 56 to 91).

WHAT THIS SCRIPT DOES, IN ORDER
  1. Reads the published tickers from config/settings.yaml (section 'visualisation').
  2. Reads their rows from data/curated/ and data/marts/, and prepares each company
     (src/viz/chart_data.py). Stops if the two layers do not belong together.
     Reads the owner's list of known data problems (src/viz/known_data_issues.py, decision 69).
  3. Turns each company into compact JSON: the dates once, and values with 6 significant digits.
  4. Fills page_template.html with the Plotly library, the settings, the data and page_script.js,
     and writes ONE file that opens without internet and without Python.

WHAT THIS SCRIPT DOES NOT DO
  - Calculate indicators, or change any stored table.
  - Draw: the browser does it, with page_script.js.

HOW TO RUN (from the project root folder, inside the venv)
    .venv/Scripts/python.exe -m src.viz.build_chart_page
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

from src.common.files import write_text_file
from src.common.paths import (
    curated_folder, known_data_issues_csv_path, marts_folder, path_relative_to_project, reports_folder,
    universe_csv_file_path,
)
from src.common.settings import load_project_settings
from src.common.universe import load_universe_table
from src.viz.chart_data import ChartData, load_chart_tables, prepare_chart_data
from src.viz.known_data_issues import issues_as_positions, load_known_data_issues

page_template_path = Path(__file__).with_name("page_template.html")
page_script_path = Path(__file__).with_name("page_script.js")

# The settings the page itself needs, copied from the 'visualisation' section.
names_of_settings_used_by_the_page = [
    "opening_ticker", "years_shown_at_opening", "time_frame_buttons_in_years", "minimum_pixels_per_candle",
    "usual_levels", "strongest_opacity_of_background", "dividend_label_from_percent_of_price", "colours",
]


def safe_inside_script_element(json_text: str) -> str:
    """'</' inside a <script> element could end it too early; '<\\/' means the same in JSON."""
    return json_text.replace("</", "<\\/")


def values_as_compact_json(values: pd.Series) -> str:
    """A JSON list with 6 significant digits per value (for display only); blanks become null."""
    return "[" + ",".join("null" if pd.isna(value) else f"{value:.6g}" for value in values) + "]"


def dividends_as_json(chart_data: ChartData) -> str:
    """
    One list each: the position of the ex-date in the list of days, the amount, and its size in % of
    the previous close. An ex-date without a bar takes the next available day.
    """
    dividends = chart_data.dividends
    days = chart_data.daily["session_date"].searchsorted(dividends["ex_date"])
    if (days >= len(chart_data.daily)).any():
        raise ValueError(f"{chart_data.ticker}: a dividend is later than the last day with prices")
    return (
        f'{{"days":{json.dumps(days.tolist())},"amounts":{values_as_compact_json(dividends["amount"])},'
        f'"percents":{values_as_compact_json(dividends["percent_of_previous_close"])}}}'
    )


def ichimoku_cloud_as_json(chart_data: ChartData) -> str:
    """
    The dates after the last session where the cloud is drawn, and its two edges: one value per
    available day, then one per future day (decision 68).
    """
    cloud = chart_data.ichimoku_cloud
    number_of_days = len(chart_data.daily)
    if cloud["drawn_date"].iloc[:number_of_days].tolist() != chart_data.daily["session_date"].tolist():
        raise ValueError(f"{chart_data.ticker}: the cloud and the prices do not have the same days")
    future_dates = cloud["drawn_date"].iloc[number_of_days:].dt.strftime("%Y-%m-%d").tolist()
    return (
        f'{{"future_dates":{json.dumps(future_dates)},"span_a":{values_as_compact_json(cloud["span_a"])},'
        f'"span_b":{values_as_compact_json(cloud["span_b"])}}}'
    )


def swing_points_as_json(chart_data: ChartData) -> str:
    """
    The confirmed swing highs and lows, in the order they were confirmed: price, and the positions of
    the day of the swing and of its confirmation in the list of days (decisions 37 and 70).
    """
    days = pd.Index(chart_data.daily["session_date"])
    swings_by_type = {}
    for swing_type in ("high", "low"):
        swings = chart_data.swing_points[chart_data.swing_points["swing_type"] == swing_type].sort_values("confirmation_date")
        swing_days = days.get_indexer(swings["peak_date"])
        confirmation_days = days.get_indexer(swings["confirmation_date"])
        if (swing_days < 0).any() or (confirmation_days < 0).any():
            raise ValueError(f"{chart_data.ticker}: a swing point is on a day without prices")
        swings_by_type[swing_type] = (
            f'{{"prices":{values_as_compact_json(swings["price"])},"days":{json.dumps(swing_days.tolist())},'
            f'"confirmation_days":{json.dumps(confirmation_days.tolist())}}}'
        )
    return f'{{"high":{swings_by_type["high"]},"low":{swings_by_type["low"]}}}'


def company_as_json(chart_data: ChartData, known_data_issues: pd.DataFrame) -> str:
    """
    One company: ticker, name, dates, one list per column of the daily table, dividends, cloud,
    swings and known data problems.
    """
    issues = issues_as_positions(known_data_issues, chart_data.ticker, chart_data.daily["session_date"])
    dates = chart_data.daily["session_date"].dt.strftime("%Y-%m-%d").tolist()
    columns = ",".join(
        f"{json.dumps(column_name)}:{values_as_compact_json(chart_data.daily[column_name])}"
        for column_name in chart_data.daily.columns.drop("session_date")
    )
    return safe_inside_script_element(
        f'{{"ticker":{json.dumps(chart_data.ticker)},"name":{json.dumps(chart_data.company_name)},'
        f'"dates":{json.dumps(dates, separators=(",", ":"))},"columns":{{{columns}}},'
        f'"dividends":{dividends_as_json(chart_data)},'
        f'"ichimoku_cloud":{ichimoku_cloud_as_json(chart_data)},'
        f'"swing_points":{swing_points_as_json(chart_data)},'
        f'"known_issues":{json.dumps(issues)}}}'
    )


def fill_page_template(
    companies: list[ChartData], known_data_issues: pd.DataFrame, project_settings: dict
) -> str:
    """The complete HTML page as text."""
    visualisation_settings = project_settings["visualisation"]
    page_settings = {name: visualisation_settings[name] for name in names_of_settings_used_by_the_page}
    page_settings["data_source_name"] = project_settings["source"]["data_source_name"]
    page_settings["companies"] = [{"ticker": company.ticker, "name": company.company_name} for company in companies]
    content_of_each_placeholder = {
        "__PAGE_SETTINGS__": safe_inside_script_element(json.dumps(page_settings)),
        "__PAGE_SCRIPT__": page_script_path.read_text(encoding="utf-8"),
        "__COMPANY_DATA__": "\n".join(
            f'<script type="application/json" id="company-{company.ticker}">{company_as_json(company, known_data_issues)}</script>'
            for company in companies
        ),
        "__PLOTLY_LIBRARY__": get_plotlyjs(),
    }
    page = page_template_path.read_text(encoding="utf-8")
    for placeholder, content in content_of_each_placeholder.items():
        if page.count(placeholder) != 1:
            raise ValueError(f"{placeholder} must appear exactly once in {page_template_path.name}")
        page = page.replace(placeholder, content)
    return page


def main() -> None:
    project_settings = load_project_settings()
    visualisation_settings = project_settings["visualisation"]
    tickers = visualisation_settings["published_tickers"]

    chart_tables = load_chart_tables(curated_folder, marts_folder, project_settings, tickers)
    companies = [prepare_chart_data(chart_tables, ticker, project_settings) for ticker in tickers]
    known_data_issues = load_known_data_issues(
        known_data_issues_csv_path, set(load_universe_table(universe_csv_file_path)["symbol"])
    )

    page_file_path = reports_folder / visualisation_settings["page_file_name"]
    write_text_file(fill_page_template(companies, known_data_issues, project_settings), page_file_path)
    print(
        f"{len(companies)} companies from snapshot {chart_tables.snapshot_id}: "
        f"{path_relative_to_project(page_file_path)} ({page_file_path.stat().st_size / 1e6:.1f} MB)"
    )


if __name__ == "__main__":
    main()
