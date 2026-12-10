"""
Read-only data profiling of ONE ticker's raw file, to gather evidence before the
data-quality checks are defined (step 2.1 of the transform phase).

WHAT THIS SCRIPT DOES, IN ORDER
  1. Finds the most recent raw snapshot whose _manifest.json status is COMPLETE
     (the same rule the transform step will follow).
  2. Reads the raw file of the chosen ticker (<TICKER>.ndjson.gz) exactly as stored:
     every line is parsed as JSON, without any type conversion, so nulls and value
     types reflect the file.
  3. Measures the data (sections A to L of the report):
       A. schema (columns, value types, unexpected or missing columns)
       B. row count and first/last session_date (compared with the manifest)
       C. nulls per column
       D. duplicate session_date values and dates out of order
       E. dates that fall on a weekend
       F. gaps between consecutive dates (count per gap size, 10 largest gaps)
       G. prices of zero or below, volume of zero or below
       H. OHLC rules, each rule counted separately
       I. adj_close compared with close
       J. corporate-action rows (dividends, splits) and rows without prices
       K. the 10 largest absolute close-to-close moves
       L. columns expected to hold a single value (ticker, source, fetched_at_utc)
  4. Writes the report as Markdown to data/meta/profiling/ and prints it to the console.

WHAT THIS SCRIPT DOES NOT DO
  - Write anything to data/curated/ or data/quarantine/.
  - Decide what is a "bad row": there are no thresholds and no pass/fail rules here.
    It only lists and counts, so the owner can decide the checks from evidence.
  - Modify the raw file.

HOW TO RUN (from the project root folder, inside the venv)
    .venv/Scripts/python.exe src/quality/data_profiling.py
"""

from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


# =============================================================================
# SETTINGS
# =============================================================================

# The project root is two folders above this file: src/quality/ -> src/ -> project root.
project_root_folder = Path(__file__).resolve().parents[2]

raw_dataset_folder = (
    project_root_folder / "data" / "raw" / "source=yfinance" / "dataset=bars_1d"
)
profiling_reports_folder = project_root_folder / "data" / "meta" / "profiling"

# The ticker whose raw file is profiled.
ticker_to_profile = "AAPL"

# How many rows to show in the "largest" lists (gaps, moves, ratio decreases).
number_of_rows_in_top_lists = 10

# Columns the extraction script is expected to write (AGENTS.md section 7).
expected_raw_columns = [
    "ticker", "session_date", "open", "high", "low", "close", "adj_close",
    "volume", "dividends", "stock_splits", "source", "fetched_at_utc",
]
price_columns = ["open", "high", "low", "close", "adj_close"]
columns_expected_to_hold_one_value = ["ticker", "source", "fetched_at_utc"]


# =============================================================================
# STEP 1: FIND THE MOST RECENT COMPLETE SNAPSHOT
# =============================================================================

def find_latest_complete_snapshot_folder(dataset_folder: Path) -> tuple[Path, dict]:
    """
    Returns the most recent 'snapshot_id=...' folder whose manifest says COMPLETE,
    together with the manifest content. Folders without a manifest, or with status
    IN_PROGRESS / INCOMPLETE, are ignored.
    """
    snapshot_folders_newest_first = sorted(
        (folder for folder in dataset_folder.glob("snapshot_id=*") if folder.is_dir()),
        key=lambda folder: folder.name,
        reverse=True,
    )
    for snapshot_folder in snapshot_folders_newest_first:
        manifest_file_path = snapshot_folder / "_manifest.json"
        if not manifest_file_path.is_file():
            continue
        manifest_content = json.loads(manifest_file_path.read_text(encoding="utf-8"))
        if manifest_content.get("status") == "COMPLETE":
            return snapshot_folder, manifest_content
    raise FileNotFoundError(f"No COMPLETE snapshot found in {dataset_folder}")


# =============================================================================
# STEP 2: READ THE RAW FILE AS STORED
# =============================================================================

def read_raw_records_as_stored(raw_file_path: Path) -> list[dict]:
    """Parses every NDJSON line into a Python dict, with no type conversion."""
    raw_records_as_stored = []
    with gzip.open(raw_file_path, "rt", encoding="utf-8") as raw_file:
        for line_text in raw_file:
            if line_text.strip():
                raw_records_as_stored.append(json.loads(line_text))
    return raw_records_as_stored


# =============================================================================
# REPORT HELPERS
# =============================================================================

def format_value_for_report(value) -> str:
    """Shows values as stored: 'null' for nulls, full precision for numbers."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "null"
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return str(value)


def table_as_markdown(table: pd.DataFrame) -> str:
    """Renders a small table as Markdown (avoids the extra 'tabulate' dependency)."""
    if table.empty:
        return "_(no rows)_"
    header_line = "| " + " | ".join(str(column) for column in table.columns) + " |"
    separator_line = "|" + "---|" * len(table.columns)
    body_lines = [
        "| " + " | ".join(format_value_for_report(value) for value in row) + " |"
        for row in table.itertuples(index=False)
    ]
    return "\n".join([header_line, separator_line, *body_lines])


# =============================================================================
# STEP 3: THE MEASUREMENTS (one function per report section)
# =============================================================================

def section_a_schema(raw_records_as_stored: list[dict]) -> str:
    # Count the JSON value types found for every column, across all rows.
    value_types_per_column: dict[str, dict[str, int]] = {}
    for record in raw_records_as_stored:
        for column_name, value in record.items():
            type_name = "null" if value is None else type(value).__name__
            type_counts = value_types_per_column.setdefault(column_name, {})
            type_counts[type_name] = type_counts.get(type_name, 0) + 1

    found_columns = list(value_types_per_column)
    unexpected_columns = [c for c in found_columns if c not in expected_raw_columns]
    missing_columns = [c for c in expected_raw_columns if c not in found_columns]

    # Rows that do not carry every column (a key absent from the JSON line).
    rows_with_missing_keys = sum(
        1 for record in raw_records_as_stored if set(found_columns) - set(record)
    )

    schema_table = pd.DataFrame(
        {
            "column": found_columns,
            "value types found (type: count)": [
                ", ".join(f"{t}: {n}" for t, n in value_types_per_column[c].items())
                for c in found_columns
            ],
        }
    )
    return "\n".join([
        "## A. Schema",
        "",
        table_as_markdown(schema_table),
        "",
        f"- Unexpected columns: {unexpected_columns or 'none'}",
        f"- Missing expected columns: {missing_columns or 'none'}",
        f"- Rows where at least one column key is absent: {rows_with_missing_keys}",
    ])


def section_b_rows_and_range(raw_table: pd.DataFrame, manifest_ticker_result: dict) -> str:
    first_session_date = raw_table["session_date"].min()
    last_session_date = raw_table["session_date"].max()
    rows_in_file = len(raw_table)
    rows_in_manifest = manifest_ticker_result.get("rows_saved")
    return "\n".join([
        "## B. Row count and date range",
        "",
        f"- Rows in file: {rows_in_file}",
        f"- Rows according to the manifest: {rows_in_manifest} "
        f"({'match' if rows_in_file == rows_in_manifest else 'MISMATCH'})",
        f"- First session_date: {format_value_for_report(first_session_date)} "
        f"(manifest: {manifest_ticker_result.get('first_session_date')})",
        f"- Last session_date: {format_value_for_report(last_session_date)} "
        f"(manifest: {manifest_ticker_result.get('last_session_date')})",
    ])


def section_c_nulls(raw_table: pd.DataFrame) -> str:
    null_count_table = pd.DataFrame(
        {
            "column": raw_table.columns,
            "null count": [int(raw_table[c].isna().sum()) for c in raw_table.columns],
        }
    )
    return "\n".join(["## C. Nulls per column", "", table_as_markdown(null_count_table)])


def section_d_duplicates_and_order(raw_table: pd.DataFrame) -> str:
    duplicated_dates = raw_table.loc[
        raw_table["session_date"].duplicated(keep=False), "session_date"
    ]
    # A date out of order is one that is not strictly after the previous line of the file.
    rows_not_after_previous_row = int(
        (raw_table["session_date"].diff().dt.days <= 0).sum()
    )
    return "\n".join([
        "## D. Duplicates and order",
        "",
        f"- Rows sharing a session_date with another row: {len(duplicated_dates)}",
        f"- Distinct duplicated dates: "
        f"{sorted(format_value_for_report(d) for d in duplicated_dates.unique()) or 'none'}",
        f"- Rows whose date is not after the previous row (file order): "
        f"{rows_not_after_previous_row}",
    ])


def section_e_weekends(raw_table: pd.DataFrame) -> str:
    weekend_rows = raw_table[raw_table["session_date"].dt.day_of_week >= 5]
    weekend_table = pd.DataFrame(
        {
            "session_date": weekend_rows["session_date"],
            "weekday": weekend_rows["session_date"].dt.day_name(),
        }
    )
    return "\n".join([
        "## E. Weekend dates",
        "",
        f"- Rows dated on a Saturday or Sunday: {len(weekend_rows)}",
        "",
        table_as_markdown(weekend_table),
    ])


def section_f_gaps(raw_table: pd.DataFrame) -> str:
    # Calendar days between each date and the previous one (sorted, unique dates).
    sorted_unique_dates = raw_table["session_date"].drop_duplicates().sort_values()
    gaps_table = pd.DataFrame(
        {
            "previous session_date": sorted_unique_dates.shift(1),
            "session_date": sorted_unique_dates,
            "calendar days apart": sorted_unique_dates.diff().dt.days,
        }
    ).dropna()
    gaps_table["calendar days apart"] = gaps_table["calendar days apart"].astype(int)

    count_per_gap_size = (
        gaps_table["calendar days apart"]
        .value_counts()
        .sort_index()
        .rename_axis("calendar days apart")
        .reset_index(name="occurrences")
    )
    largest_gaps = gaps_table.sort_values(
        ["calendar days apart", "session_date"], ascending=[False, True]
    ).head(number_of_rows_in_top_lists)
    return "\n".join([
        "## F. Gaps between consecutive dates",
        "",
        "Count per gap size (1 = next calendar day, 3 = Friday to Monday):",
        "",
        table_as_markdown(count_per_gap_size),
        "",
        f"The {number_of_rows_in_top_lists} largest gaps:",
        "",
        table_as_markdown(largest_gaps),
    ])


def section_g_non_positive_values(raw_table: pd.DataFrame) -> str:
    checked_columns = price_columns + ["volume"]
    counts_table = pd.DataFrame(
        {
            "column": checked_columns,
            "rows with value < 0": [int((raw_table[c] < 0).sum()) for c in checked_columns],
            "rows with value = 0": [int((raw_table[c] == 0).sum()) for c in checked_columns],
        }
    )
    zero_or_negative_volume_rows = raw_table.loc[
        raw_table["volume"] <= 0, ["session_date", "open", "high", "low", "close", "volume"]
    ]
    return "\n".join([
        "## G. Values of zero or below",
        "",
        table_as_markdown(counts_table),
        "",
        "Rows with volume of zero or below:",
        "",
        table_as_markdown(zero_or_negative_volume_rows),
    ])


def section_h_ohlc_rules(raw_table: pd.DataFrame) -> str:
    # Each rule is counted on its own, so one row can appear under several rules.
    ohlc_rule_violations = {
        "high < low": raw_table["high"] < raw_table["low"],
        "open > high": raw_table["open"] > raw_table["high"],
        "close > high": raw_table["close"] > raw_table["high"],
        "open < low": raw_table["open"] < raw_table["low"],
        "close < low": raw_table["close"] < raw_table["low"],
    }
    counts_table = pd.DataFrame(
        {
            "rule broken": list(ohlc_rule_violations),
            "rows": [int(mask.sum()) for mask in ohlc_rule_violations.values()],
        }
    )
    any_violation_mask = pd.concat(ohlc_rule_violations, axis=1).any(axis=1)
    violating_rows = raw_table.loc[
        any_violation_mask, ["session_date", "open", "high", "low", "close", "volume"]
    ]
    return "\n".join([
        "## H. OHLC rules",
        "",
        table_as_markdown(counts_table),
        "",
        f"Rows breaking at least one rule: {len(violating_rows)}",
        "",
        table_as_markdown(violating_rows),
    ])


def section_i_adjusted_close(raw_table: pd.DataFrame) -> str:
    adj_close_above_close_rows = raw_table.loc[
        raw_table["adj_close"] > raw_table["close"], ["session_date", "close", "adj_close"]
    ]

    # Going forward in time, the ratio adj_close / close is expected never to decrease:
    # each dividend only rescales the dates BEFORE it. Every decrease is counted and the
    # largest are listed by size, without any threshold, so rounding noise and real
    # breaks can both be seen.
    ratio_table = raw_table[["session_date", "close", "adj_close"]].copy()
    ratio_table["adj_close / close"] = ratio_table["adj_close"] / ratio_table["close"]
    ratio_table["change vs previous row"] = ratio_table["adj_close / close"].diff()
    ratio_decreases = ratio_table[ratio_table["change vs previous row"] < 0]
    largest_ratio_decreases = ratio_decreases.sort_values("change vs previous row").head(
        number_of_rows_in_top_lists
    )
    return "\n".join([
        "## I. adj_close compared with close",
        "",
        f"- Rows where adj_close > close: {len(adj_close_above_close_rows)}",
        "",
        table_as_markdown(adj_close_above_close_rows.head(number_of_rows_in_top_lists)),
        "",
        f"- Rows where the ratio adj_close / close decreases vs the previous row: "
        f"{len(ratio_decreases)}",
        f"- Ratio on the first row: {ratio_table['adj_close / close'].iloc[0]}",
        f"- Ratio on the last row: {ratio_table['adj_close / close'].iloc[-1]}",
        "",
        f"The {number_of_rows_in_top_lists} largest decreases:",
        "",
        table_as_markdown(largest_ratio_decreases),
    ])


def section_j_corporate_actions(raw_table: pd.DataFrame) -> str:
    dividend_rows = raw_table.loc[
        raw_table["dividends"] != 0, ["session_date", "close", "adj_close", "dividends"]
    ]
    split_rows = raw_table.loc[
        raw_table["stock_splits"] != 0, ["session_date", "open", "close", "stock_splits"]
    ]
    price_is_missing = raw_table[price_columns].isna()
    rows_without_any_price = raw_table.loc[price_is_missing.all(axis=1)]
    rows_with_some_prices_missing = raw_table.loc[
        price_is_missing.any(axis=1) & ~price_is_missing.all(axis=1)
    ]
    return "\n".join([
        "## J. Corporate actions and rows without prices",
        "",
        f"- Rows with a dividend: {len(dividend_rows)}",
        f"- Rows with a split: {len(split_rows)}",
        f"- Rows with no price at all: {len(rows_without_any_price)}",
        f"- Rows with some (not all) prices missing: {len(rows_with_some_prices_missing)}",
        "",
        "Splits:",
        "",
        table_as_markdown(split_rows),
        "",
        "Dividends:",
        "",
        table_as_markdown(dividend_rows),
        "",
        "Rows with no price at all:",
        "",
        table_as_markdown(rows_without_any_price),
    ])


def section_k_largest_moves(raw_table: pd.DataFrame) -> str:
    moves_table = raw_table[["session_date", "close"]].copy()
    moves_table["previous session_date"] = moves_table["session_date"].shift(1)
    moves_table["previous close"] = moves_table["close"].shift(1)
    moves_table["close-to-close change %"] = (
        (moves_table["close"] / moves_table["previous close"] - 1) * 100
    ).round(4)
    largest_moves = (
        moves_table.dropna(subset=["close-to-close change %"])
        .assign(absolute_change=lambda t: t["close-to-close change %"].abs())
        .sort_values("absolute_change", ascending=False)
        .head(number_of_rows_in_top_lists)
    )[["previous session_date", "session_date", "previous close", "close",
       "close-to-close change %"]]
    return "\n".join([
        "## K. Largest close-to-close moves",
        "",
        "Based on 'close' (split-adjusted by Yahoo, not dividend-adjusted).",
        "",
        table_as_markdown(largest_moves),
    ])


def section_l_single_value_columns(raw_table: pd.DataFrame) -> str:
    distinct_values_table = pd.DataFrame(
        {
            "column": columns_expected_to_hold_one_value,
            "distinct values": [
                raw_table[c].nunique(dropna=False) for c in columns_expected_to_hold_one_value
            ],
            "values (first 5)": [
                ", ".join(map(str, raw_table[c].drop_duplicates().head(5)))
                for c in columns_expected_to_hold_one_value
            ],
        }
    )
    return "\n".join([
        "## L. Columns expected to hold a single value",
        "",
        table_as_markdown(distinct_values_table),
    ])


# =============================================================================
# MAIN
# =============================================================================

def main() -> None:
    # Step 1: locate the data.
    snapshot_folder, manifest_content = find_latest_complete_snapshot_folder(raw_dataset_folder)
    snapshot_id = manifest_content["snapshot_id"]
    raw_file_path = snapshot_folder / f"{ticker_to_profile}.ndjson.gz"

    # Step 2: read the file as stored, then build a table for the measurements.
    # The table only parses session_date into a date; every other value is kept as read.
    raw_records_as_stored = read_raw_records_as_stored(raw_file_path)
    raw_table = pd.DataFrame(raw_records_as_stored)
    raw_table["session_date"] = pd.to_datetime(raw_table["session_date"], format="%Y-%m-%d")

    # Step 3: measure.
    report_sections = [
        "\n".join([
            f"# Data profiling report: {ticker_to_profile}",
            "",
            f"- Snapshot: `{snapshot_id}` (manifest status {manifest_content['status']})",
            f"- File: `{raw_file_path.relative_to(project_root_folder).as_posix()}`",
            f"- Generated at (UTC): "
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
            "- Read-only: no thresholds, no pass/fail. Counts and lists only.",
        ]),
        section_a_schema(raw_records_as_stored),
        section_b_rows_and_range(
            raw_table, manifest_content["per_ticker_results"].get(ticker_to_profile, {})
        ),
        section_c_nulls(raw_table),
        section_d_duplicates_and_order(raw_table),
        section_e_weekends(raw_table),
        section_f_gaps(raw_table),
        section_g_non_positive_values(raw_table),
        section_h_ohlc_rules(raw_table),
        section_i_adjusted_close(raw_table),
        section_j_corporate_actions(raw_table),
        section_k_largest_moves(raw_table),
        section_l_single_value_columns(raw_table),
    ]
    report_text = "\n\n".join(report_sections) + "\n"

    # Step 4: save and print.
    profiling_reports_folder.mkdir(parents=True, exist_ok=True)
    report_file_path = (
        profiling_reports_folder / f"data_profiling_{ticker_to_profile}_{snapshot_id}.md"
    )
    report_file_path.write_text(report_text, encoding="utf-8")
    print(report_text)
    print(f"Report saved to {report_file_path.relative_to(project_root_folder).as_posix()}")


if __name__ == "__main__":
    main()
