"""
One-off, read-only validation of quality check R17 ("session_date is an NYSE trading day")
on EVERY raw file, before R17 is locked (step 2.2 of the transform phase).

WHAT THIS SCRIPT DOES, IN ORDER
  1. Finds the most recent raw snapshot whose _manifest.json status is COMPLETE.
  2. Builds the NYSE trading calendar with pandas_market_calendars, from the fixed project
     start (config/settings.yaml, section 'calendar') to the last session_date in the snapshot.
  3. Reads the session_date and volume of every row of every ticker file.
  4. Lists the rows that R17 WOULD quarantine:
       - rows dated on a day the NYSE was closed,
       - rows dated before the calendar start.
  5. Writes a Markdown report to data/meta/profiling/ and prints it to the console.

WHAT THIS SCRIPT DOES NOT DO
  - Quarantine anything, or write to data/curated/ or data/quarantine/.
  - Check the other direction (trading days without a row): not a check (decision 19).

HOW TO RUN (from the project root folder, inside the venv)
    .venv/Scripts/python.exe -m src.quality.validate_trading_calendar

The exchange and the calendar start are set in config/settings.yaml (section 'calendar').
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

import pandas as pd

from src.common.files import write_text_file
from src.common.markdown_tables import table_as_markdown
from src.common.paths import path_relative_to_project, profiling_reports_folder, raw_dataset_folder
from src.common.settings import load_project_settings
from src.common.snapshots import find_latest_complete_snapshot_folder, read_raw_records_as_stored
from src.common.trading_calendar import trading_days_as_text


# =============================================================================
# SETTINGS (read from config/settings.yaml; change them there)
# =============================================================================

project_settings = load_project_settings()

dataset_snapshots_folder = raw_dataset_folder(
    project_settings["source"]["data_source_name"], project_settings["source"]["dataset_name"]
)

# Fixed calendar start agreed with the owner (decision 19).
calendar_start_date_text = project_settings["calendar"]["calendar_start_date"]
exchange_calendar_name = project_settings["calendar"]["exchange_calendar_name"]


def main() -> None:
    # Step 1: locate the data.
    snapshot_folder, manifest_content = find_latest_complete_snapshot_folder(dataset_snapshots_folder)
    snapshot_id = manifest_content["snapshot_id"]
    ticker_file_paths = sorted(snapshot_folder.glob("*.ndjson.gz"))

    # Step 3 (read first, so the calendar end can be the last date in the data).
    # For each date: the tickers that have a row on it, and the volume of that row.
    rows_per_session_date: dict[str, list[tuple[str, object]]] = defaultdict(list)
    total_rows_read = 0
    for ticker_file_path in ticker_file_paths:
        ticker_symbol = ticker_file_path.name.removesuffix(".ndjson.gz")
        for record in read_raw_records_as_stored(ticker_file_path):
            rows_per_session_date[record["session_date"]].append(
                (ticker_symbol, record.get("volume"))
            )
            total_rows_read += 1
    last_session_date_text = max(rows_per_session_date)

    # Step 2: exchange trading days, as YYYY-MM-DD text like session_date.
    nyse_trading_days_text = set(
        trading_days_as_text(exchange_calendar_name, calendar_start_date_text, last_session_date_text)
    )

    # Step 4: dates R17 would reject, one line per date.
    rejected_dates_summary = []
    for session_date_text, rows_on_date in sorted(rows_per_session_date.items()):
        if session_date_text in nyse_trading_days_text:
            continue
        reason = (
            "before calendar start"
            if session_date_text < calendar_start_date_text
            else "NYSE closed"
        )
        volumes_on_date = [volume for _, volume in rows_on_date]
        rejected_dates_summary.append(
            {
                "session_date": session_date_text,
                "weekday": pd.Timestamp(session_date_text).day_name(),
                "reason": reason,
                "rows (tickers)": len(rows_on_date),
                "rows with volume = 0": sum(1 for v in volumes_on_date if v == 0),
                "tickers (first 10)": ", ".join(t for t, _ in rows_on_date[:10]),
            }
        )
    rejected_dates_table = pd.DataFrame(rejected_dates_summary)
    rows_that_r17_would_quarantine = (
        int(rejected_dates_table["rows (tickers)"].sum()) if not rejected_dates_table.empty else 0
    )

    # Rows per ticker, to see whether the problem is concentrated.
    rejected_rows_per_ticker: dict[str, int] = defaultdict(int)
    for summary_line in rejected_dates_summary:
        for ticker_symbol, _ in rows_per_session_date[summary_line["session_date"]]:
            rejected_rows_per_ticker[ticker_symbol] += 1
    rejected_rows_per_ticker_table = pd.DataFrame(
        sorted(rejected_rows_per_ticker.items(), key=lambda item: (-item[1], item[0])),
        columns=["ticker", "rows R17 would quarantine"],
    )

    # Step 5: report.
    report_text = "\n".join([
        f"# Trading calendar validation (check R17): snapshot {snapshot_id}",
        "",
        f"- Generated at (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Calendar: {exchange_calendar_name} (pandas_market_calendars), "
        f"{calendar_start_date_text} to {last_session_date_text}, "
        f"{len(nyse_trading_days_text)} trading days",
        f"- Ticker files read: {len(ticker_file_paths)}",
        f"- Rows read: {total_rows_read}",
        f"- Distinct session_dates in the data: {len(rows_per_session_date)}",
        f"- **Rows R17 would quarantine: {rows_that_r17_would_quarantine}** "
        f"on {len(rejected_dates_table)} distinct dates",
        "",
        "## Dates R17 would reject",
        "",
        table_as_markdown(rejected_dates_table),
        "",
        "## Rows R17 would quarantine, per ticker",
        "",
        table_as_markdown(rejected_rows_per_ticker_table),
        "",
    ])
    profiling_reports_folder.mkdir(parents=True, exist_ok=True)
    report_file_path = profiling_reports_folder / f"trading_calendar_validation_{snapshot_id}.md"
    write_text_file(report_text, report_file_path)
    print(report_text)
    print(f"Report saved to {path_relative_to_project(report_file_path)}")


if __name__ == "__main__":
    main()
