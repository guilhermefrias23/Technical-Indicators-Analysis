"""
Known data problems: reads config/known_data_issues.csv, the list the owner edits by hand (decision 69).

WHAT THIS MODULE DOES
  - load_known_data_issues: reads and checks the file. Stops with the line number if something is wrong.
  - issues_as_positions: for ONE ticker, where each problem starts and ends in its list of days.

THE FILE, ONE ROW PER PROBLEM
  - ticker       must be in config/universe.csv
  - issue_type   unreliable_period   prices and volume cannot be trusted: shading on every panel
                 false_price_drop    one day whose fall never happened: a vertical line
                 unreliable_volume   only the volume is wrong or says little: shading on volume panels
  - start_date   first day of the problem; empty = since the first day with prices
  - end_date     last day of the problem (the same as start_date for a false_price_drop)
  - note         the text shown on the chart
  Dates may be YYYY-MM-DD or DD/MM/YYYY, because Excel rewrites them (decision 25).

WHAT THIS MODULE DOES NOT DO
  - Look for problems, add any to the list, or change a price (decisions 17 and 32).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

column_names = ["ticker", "issue_type", "start_date", "end_date", "note"]
issue_types = ["unreliable_period", "false_price_drop", "unreliable_volume"]


class KnownDataIssuesNotUsable(Exception):
    """The list has a mistake. Nothing is drawn until the owner corrects it."""


def parse_date(date_text: str) -> pd.Timestamp:
    """Reads YYYY-MM-DD or DD/MM/YYYY; an empty cell becomes NaT."""
    if date_text == "":
        return pd.NaT
    for date_format in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return pd.Timestamp(datetime.strptime(date_text, date_format))
        except ValueError:
            continue
    raise ValueError(f"'{date_text}' is not a date (use YYYY-MM-DD)")


def problem_with_row(row: pd.Series, tickers_in_universe: set[str]) -> str | None:
    """The first mistake found in one row, or None if the row is correct."""
    if row["ticker"] not in tickers_in_universe:
        return f"ticker '{row['ticker']}' is not in universe.csv"
    if row["issue_type"] not in issue_types:
        return f"issue_type '{row['issue_type']}' must be one of: {', '.join(issue_types)}"
    if row["note"] == "":
        return "the note is empty"
    try:
        start_date, end_date = parse_date(row["start_date"]), parse_date(row["end_date"])
    except ValueError as error:
        return str(error)
    if pd.isna(end_date):
        return "end_date is empty"
    if row["issue_type"] == "false_price_drop" and start_date != end_date:
        return "a false_price_drop is one day: start_date and end_date must be the same"
    if start_date > end_date:
        return "start_date is after end_date"
    return None


def load_known_data_issues(issues_csv_path: Path, tickers_in_universe: set[str]) -> pd.DataFrame:
    """Every row of the file, checked, with real dates (start_date is NaT when the cell is empty)."""
    issues = pd.read_csv(issues_csv_path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    if list(issues.columns) != column_names:
        raise KnownDataIssuesNotUsable(f"{issues_csv_path.name}: the columns must be {', '.join(column_names)}")
    issues = issues.apply(lambda column_values: column_values.str.strip())

    # Line 1 of the file is the header. Rows that Excel left completely empty are ignored.
    issues.index = issues.index + 2
    issues = issues[(issues != "").any(axis="columns")]
    for line_number, row in issues.iterrows():
        problem = problem_with_row(row, tickers_in_universe)
        if problem:
            raise KnownDataIssuesNotUsable(f"{issues_csv_path.name}, line {line_number}: {problem}")

    for date_column in ("start_date", "end_date"):
        issues[date_column] = pd.to_datetime(issues[date_column].map(parse_date))
    return issues.reset_index(drop=True)


def issues_as_positions(issues: pd.DataFrame, ticker: str, session_dates: pd.Series) -> list[dict]:
    """
    One item per problem of this ticker: type, note, and the positions of its first and last day in
    session_dates. Stops if a problem has no day with prices, or ends after the last one.
    """
    days = pd.DatetimeIndex(session_dates)
    items = []
    for issue in issues[issues["ticker"] == ticker].itertuples():
        first_day = 0 if pd.isna(issue.start_date) else int(days.searchsorted(issue.start_date, side="left"))
        last_day = int(days.searchsorted(issue.end_date, side="right")) - 1
        if first_day > last_day or issue.end_date > days[-1]:
            raise KnownDataIssuesNotUsable(
                f"{ticker}: the {issue.issue_type} ending on {issue.end_date:%Y-%m-%d} does not match the days with prices"
            )
        items.append({"type": issue.issue_type, "first_day": first_day, "last_day": last_day, "note": issue.note})
    return items
