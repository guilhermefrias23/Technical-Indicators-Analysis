"""
Renders small pandas tables as Markdown for the diagnostic reports
(avoids the extra 'tabulate' dependency that pandas.to_markdown needs).
"""

from __future__ import annotations

import pandas as pd


def format_value_for_report(value) -> str:
    """Shows values as stored: 'null' for nulls, full precision for numbers, dates as YYYY-MM-DD."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "null"
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return str(value)


def table_as_markdown(table: pd.DataFrame) -> str:
    """Renders a table as Markdown; an empty table becomes '_(no rows)_'."""
    if table.empty:
        return "_(no rows)_"
    header_line = "| " + " | ".join(str(column) for column in table.columns) + " |"
    separator_line = "|" + "---|" * len(table.columns)
    body_lines = [
        "| " + " | ".join(format_value_for_report(value) for value in row) + " |"
        for row in table.itertuples(index=False)
    ]
    return "\n".join([header_line, separator_line, *body_lines])
