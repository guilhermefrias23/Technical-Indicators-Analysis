"""
Full-history extraction from yfinance for every active ticker in config/universe.csv.

WHAT THIS SCRIPT DOES, IN ORDER
  1. Reads config/universe.csv and keeps only the tickers marked active = TRUE.
  2. Prepares today's snapshot folder inside data/raw/ (one folder per UTC day).
     If an earlier run of the same UTC day left a folder, it is deleted first, so the
     folder only ever holds the files of the current run.
  3. For each ticker, one at a time:
       a. downloads its full daily price history from yfinance (at most 10 attempts),
       b. saves it immediately to the snapshot folder (one compressed file per ticker),
       c. waits a few seconds before moving on to the next ticker.
  4. Writes the list of tickers that failed to data/meta/logs/.
  5. Marks the snapshot as COMPLETE (every ticker succeeded) or INCOMPLETE.
     Only COMPLETE snapshots are meant to be used by later steps.

WHAT THIS SCRIPT DOES NOT DO
  - Transform the data, build curated tables or calculate indicators.
  - Delete snapshots of other days or any log file (that belongs to the future
    house-cleaning process).

HOW TO RUN (from the project root folder)
    python src/ingest/extract_full_snapshot.py

The only network traffic is yfinance talking to Yahoo Finance from this machine.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf


# =============================================================================
# SETTINGS
# Change these values here if you want the script to behave differently.
# =============================================================================

# The project root is two folders above this file: src/ingest/ -> src/ -> project root.
project_root_folder = Path(__file__).resolve().parents[2]

universe_csv_file_path = project_root_folder / "config" / "universe.csv"
raw_data_root_folder = project_root_folder / "data" / "raw"
logs_folder = project_root_folder / "data" / "meta" / "logs"

# Name of the data source, written into every record and into the folder path.
data_source_name = "yfinance"

# Name of the dataset, written into the folder path (daily price bars).
dataset_name = "bars_1d"

# Maximum number of download attempts per ticker before giving up and moving on.
maximum_download_attempts_per_ticker = 10

# Waiting time after a failed attempt grows with each attempt:
# attempt 1 -> 5 s, attempt 2 -> 10 s, attempt 3 -> 15 s ... capped at 60 s.
seconds_to_wait_per_failed_attempt = 5
maximum_seconds_to_wait_between_attempts = 60

# Pause between two tickers, so we stay gentle with Yahoo and avoid throttling.
seconds_to_wait_between_tickers = 2


# =============================================================================
# STEP 1: READ THE LIST OF TICKERS
# =============================================================================

def load_active_tickers_from_universe_csv(universe_csv_path: Path) -> list[str]:
    """
    Reads universe.csv and returns the tickers whose 'active' column is TRUE.

    The file comes from Excel, so this function also handles:
      - the invisible BOM character at the start of the file (encoding 'utf-8-sig'),
      - empty columns without a header,
      - empty rows at the end of the file.
    """
    universe_table = pd.read_csv(
        universe_csv_path,
        encoding="utf-8-sig",
        dtype=str,              # read everything as text, no automatic conversions
        keep_default_na=False,  # keep empty cells as "" instead of NaN
    )

    # Drop the columns that have no header (Excel leftovers named "Unnamed: 6", etc.).
    columns_with_a_real_header = [
        column_name for column_name in universe_table.columns
        if not column_name.startswith("Unnamed")
    ]
    universe_table = universe_table[columns_with_a_real_header]

    # Remove surrounding spaces from every text cell.
    universe_table = universe_table.apply(lambda column_values: column_values.str.strip())

    # Drop the rows with no ticker (empty rows at the end of the file).
    universe_table = universe_table[universe_table["symbol"] != ""]

    # Keep only active tickers. Accepts TRUE, True or true.
    rows_marked_as_active = universe_table["active"].str.upper() == "TRUE"
    active_tickers = universe_table.loc[rows_marked_as_active, "symbol"].tolist()

    # Duplicates would mean downloading the same ticker twice; stop and let the user fix the CSV.
    duplicated_tickers = sorted({ticker for ticker in active_tickers if active_tickers.count(ticker) > 1})
    if duplicated_tickers:
        raise ValueError(f"universe.csv has duplicated tickers, please fix: {duplicated_tickers}")

    return active_tickers


# =============================================================================
# STEP 3a: DOWNLOAD ONE TICKER (WITH RETRIES)
# =============================================================================

def download_full_history_for_one_ticker(ticker_symbol: str) -> pd.DataFrame:
    """
    Makes ONE call to yfinance for the full daily history of a ticker.

    Settings used:
      - period="max": the whole history Yahoo has.
      - interval="1d": one row per trading day.
      - auto_adjust=False: keep both 'Close' and 'Adj Close' columns.
      - actions=True: include the 'Dividends' and 'Stock Splits' columns.

    Raises an error if Yahoo returns no rows, so the retry logic treats it as a failure.
    """
    ticker_object = yf.Ticker(ticker_symbol)

    dataset_extraction_from_api_call = ticker_object.history(
        period="max",
        interval="1d",
        auto_adjust=False,
        actions=True,
    )

    if dataset_extraction_from_api_call is None or dataset_extraction_from_api_call.empty:
        raise ValueError("yfinance returned no rows for this ticker")

    return dataset_extraction_from_api_call


def download_full_history_with_retries(ticker_symbol: str, run_logger: logging.Logger) -> dict:
    """
    Tries to download a ticker up to 'maximum_download_attempts_per_ticker' times.

    Returns a dictionary with the outcome, so the caller knows what happened:
      - "price_history": the downloaded table, or None if every attempt failed
      - "attempts_made": how many attempts were used
      - "last_error_type": the Python error name of the last failure (empty if success)
      - "last_error_message": the error text of the last failure (empty if success)
    """
    last_error_type = ""
    last_error_message = ""

    for attempt_number in range(1, maximum_download_attempts_per_ticker + 1):
        try:
            dataset_extraction_from_api_call = download_full_history_for_one_ticker(ticker_symbol)
            return {
                "price_history": dataset_extraction_from_api_call,
                "attempts_made": attempt_number,
                "last_error_type": "",
                "last_error_message": "",
            }

        except Exception as download_error:  # any failure counts: network, throttling, no data...
            last_error_type = type(download_error).__name__
            last_error_message = str(download_error)
            run_logger.warning(
                "%s: attempt %d of %d failed (%s: %s)",
                ticker_symbol, attempt_number, maximum_download_attempts_per_ticker,
                last_error_type, last_error_message,
            )

            # Wait before trying again, unless this was the last attempt.
            if attempt_number < maximum_download_attempts_per_ticker:
                seconds_to_wait_before_next_attempt = min(
                    seconds_to_wait_per_failed_attempt * attempt_number,
                    maximum_seconds_to_wait_between_attempts,
                )
                time.sleep(seconds_to_wait_before_next_attempt)

    return {
        "price_history": None,
        "attempts_made": maximum_download_attempts_per_ticker,
        "last_error_type": last_error_type,
        "last_error_message": last_error_message,
    }


# =============================================================================
# STEP 3b: SAVE ONE TICKER TO THE RAW FOLDER
# =============================================================================

def convert_price_history_to_raw_table(
    price_history: pd.DataFrame,
    ticker_symbol: str,
    fetched_at_utc_text: str,
) -> pd.DataFrame:
    """
    Prepares the downloaded table for saving, without changing any values.

    Changes made:
      - The date (index) becomes a normal column 'session_date' in YYYY-MM-DD format.
        It is the US trading day the bar belongs to.
      - Column names become lower case with underscores ('Adj Close' -> 'adj_close').
      - Three tracking columns are added: ticker, source, fetched_at_utc.
    """
    raw_table = price_history.reset_index()

    # The date column is called 'Date' by yfinance. Keep only the calendar day.
    raw_table["Date"] = pd.to_datetime(raw_table["Date"]).dt.strftime("%Y-%m-%d")
    raw_table = raw_table.rename(columns={"Date": "session_date"})

    raw_table.columns = [
        column_name.strip().lower().replace(" ", "_") for column_name in raw_table.columns
    ]

    raw_table.insert(0, "ticker", ticker_symbol)
    raw_table["source"] = data_source_name
    raw_table["fetched_at_utc"] = fetched_at_utc_text

    return raw_table


def save_raw_table_as_compressed_ndjson_file(raw_table: pd.DataFrame, destination_file_path: Path) -> None:
    """
    Saves the table as gzip-compressed NDJSON ('.ndjson.gz'):
    one JSON object per line, one line per trading day, compressed to save disk space.
    pandas, DuckDB and most tools read '.ndjson.gz' directly, no manual unzip needed.

    The file is first written with a '.tmp' name and then renamed. If the script
    stops in the middle of writing, you are left with a '.tmp' file, never with
    a half-written file that looks valid.
    """
    temporary_file_path = destination_file_path.with_name(destination_file_path.name + ".tmp")

    raw_table.to_json(
        temporary_file_path,
        orient="records",
        lines=True,
        force_ascii=False,
        double_precision=10,
        compression="gzip",  # must be explicit: the '.tmp' name hides the '.gz' extension
    )

    os.replace(temporary_file_path, destination_file_path)


# =============================================================================
# STEPS 2, 4 AND 5: SNAPSHOT MANIFEST AND FAILED-TICKERS REPORT
# =============================================================================

def write_json_file(content: dict, destination_file_path: Path) -> None:
    """Writes a dictionary to a JSON file, using the same temporary-file safety as above."""
    temporary_file_path = destination_file_path.with_name(destination_file_path.name + ".tmp")
    temporary_file_path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary_file_path, destination_file_path)


def write_failed_tickers_report(failed_tickers_details: list[dict], report_file_path: Path) -> None:
    """
    Writes the failed tickers to a CSV file you can open in Excel.
    The file is always written, even when nothing failed (then it only has the header),
    so you can see that the run reached the end.
    """
    report_columns = ["ticker", "error_type", "error_message", "attempts_made", "failed_at_utc"]
    failed_tickers_table = pd.DataFrame(failed_tickers_details, columns=report_columns)
    failed_tickers_table.to_csv(report_file_path, index=False, encoding="utf-8-sig")


def create_run_logger(run_log_file_path: Path) -> logging.Logger:
    """Creates a logger that writes to the console and to the run log file at the same time."""
    run_logger = logging.getLogger("extract_full_snapshot")
    run_logger.setLevel(logging.INFO)
    run_logger.handlers.clear()

    message_format = logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s")

    console_output = logging.StreamHandler()
    console_output.setFormatter(message_format)
    run_logger.addHandler(console_output)

    log_file_output = logging.FileHandler(run_log_file_path, encoding="utf-8")
    log_file_output.setFormatter(message_format)
    run_logger.addHandler(log_file_output)

    return run_logger


def current_utc_time_as_text() -> str:
    """Current time in UTC, as text like 2026-11-28T19:30:05Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# =============================================================================
# STEP 2: PREPARE AN EMPTY SNAPSHOT FOLDER FOR TODAY
# =============================================================================

def clear_and_create_snapshot_folder(snapshot_folder: Path, run_logger: logging.Logger) -> None:
    """
    Makes sure today's snapshot folder exists and is EMPTY before any download starts.

    If an earlier run of the same UTC day left a folder, it is deleted completely first
    (permanent delete, no Recycle Bin). This keeps the folder, the manifest and
    universe.csv always in line: no file from an earlier run can stay behind.

    Safety guard: only a folder named 'snapshot_id=...' directly inside this dataset's
    raw folder can be deleted. Any other path stops the script.

    If Windows blocks the delete (for example a file open in another program), the
    script stops with an error and downloads nothing, so old and new files never mix.
    Log files are never touched here.
    """
    expected_parent_folder = (
        raw_data_root_folder / f"source={data_source_name}" / f"dataset={dataset_name}"
    ).resolve()

    folder_is_a_snapshot_folder_of_this_dataset = (
        snapshot_folder.resolve().parent == expected_parent_folder
        and snapshot_folder.name.startswith("snapshot_id=")
    )
    if not folder_is_a_snapshot_folder_of_this_dataset:
        raise ValueError(f"Refusing to clear a folder that is not a snapshot folder: {snapshot_folder}")

    if snapshot_folder.exists():
        run_logger.warning("Snapshot folder already exists for today, deleting it first: %s", snapshot_folder)
        try:
            # The manifest goes first: if a later file is locked and the delete stops halfway,
            # the folder has no manifest left, so it can never be mistaken for a COMPLETE snapshot.
            (snapshot_folder / "_manifest.json").unlink(missing_ok=True)
            shutil.rmtree(snapshot_folder)
        except OSError as delete_error:
            run_logger.error(
                "Could not delete %s (%s: %s). Close any program using these files and run again. "
                "Nothing was downloaded.",
                snapshot_folder, type(delete_error).__name__, delete_error,
            )
            raise

    snapshot_folder.mkdir(parents=True)


# =============================================================================
# MAIN FLOW
# =============================================================================

def main() -> None:
    # The snapshot id is the UTC date only, e.g. 20261128: one snapshot folder per UTC day.
    # The run id is the UTC start date and time, e.g. 20261128T193005Z. It is used for the
    # log file names, so a rerun on the same day never overwrites the logs of an earlier run.
    run_started_at_utc = datetime.now(timezone.utc)
    snapshot_id = run_started_at_utc.strftime("%Y%m%d")
    run_id = run_started_at_utc.strftime("%Y%m%dT%H%M%SZ")

    snapshot_folder = (
        raw_data_root_folder
        / f"source={data_source_name}"
        / f"dataset={dataset_name}"
        / f"snapshot_id={snapshot_id}"
    )
    logs_folder.mkdir(parents=True, exist_ok=True)

    manifest_file_path = snapshot_folder / "_manifest.json"
    run_log_file_path = logs_folder / f"extraction_run_{run_id}.log"
    failed_tickers_report_path = logs_folder / f"failed_tickers_{run_id}.csv"

    run_logger = create_run_logger(run_log_file_path)
    run_logger.info("Run %s started for snapshot %s. Output folder: %s", run_id, snapshot_id, snapshot_folder)

    # STEP 1: read the tickers. Done BEFORE clearing the snapshot folder, so a broken
    # universe.csv stops the run without deleting today's existing snapshot.
    active_tickers = load_active_tickers_from_universe_csv(universe_csv_file_path)
    run_logger.info("%d active tickers read from %s", len(active_tickers), universe_csv_file_path)

    # STEP 2: start from an empty snapshot folder for today (deletes an earlier run of the same day).
    clear_and_create_snapshot_folder(snapshot_folder, run_logger)

    # The manifest is written right away with status IN_PROGRESS. If the script crashes
    # or is stopped, the snapshot stays IN_PROGRESS and is never treated as usable.
    snapshot_manifest = {
        "snapshot_id": snapshot_id,
        "status": "IN_PROGRESS",
        "source": data_source_name,
        "dataset": dataset_name,
        "started_at_utc": current_utc_time_as_text(),
        "finished_at_utc": None,
        "tickers_requested": len(active_tickers),
        "tickers_succeeded": 0,
        "tickers_failed": 0,
        "failed_tickers": [],
        "per_ticker_results": {},
    }
    write_json_file(snapshot_manifest, manifest_file_path)

    failed_tickers_details: list[dict] = []

    # STEP 3: one ticker at a time: download, save, move on.
    for ticker_position, ticker_symbol in enumerate(active_tickers, start=1):
        run_logger.info("[%d/%d] %s: downloading", ticker_position, len(active_tickers), ticker_symbol)

        download_outcome = download_full_history_with_retries(ticker_symbol, run_logger)
        fetched_at_utc_text = current_utc_time_as_text()

        if download_outcome["price_history"] is None:
            # Every attempt failed: record it and move on to the next ticker.
            failed_tickers_details.append({
                "ticker": ticker_symbol,
                "error_type": download_outcome["last_error_type"],
                "error_message": download_outcome["last_error_message"],
                "attempts_made": download_outcome["attempts_made"],
                "failed_at_utc": fetched_at_utc_text,
            })
            snapshot_manifest["per_ticker_results"][ticker_symbol] = {
                "status": "FAILED",
                "attempts_made": download_outcome["attempts_made"],
            }
            run_logger.error("%s: FAILED after %d attempts", ticker_symbol, download_outcome["attempts_made"])

        else:
            # Success: save this ticker's file immediately, before downloading the next one.
            raw_table = convert_price_history_to_raw_table(
                download_outcome["price_history"], ticker_symbol, fetched_at_utc_text
            )
            ticker_file_path = snapshot_folder / f"{ticker_symbol}.ndjson.gz"
            save_raw_table_as_compressed_ndjson_file(raw_table, ticker_file_path)

            snapshot_manifest["per_ticker_results"][ticker_symbol] = {
                "status": "SAVED",
                "attempts_made": download_outcome["attempts_made"],
                "rows_saved": len(raw_table),
                "first_session_date": raw_table["session_date"].iloc[0],
                "last_session_date": raw_table["session_date"].iloc[-1],
                "fetched_at_utc": fetched_at_utc_text,
            }
            run_logger.info(
                "%s: saved %d rows (%s to %s)",
                ticker_symbol, len(raw_table),
                raw_table["session_date"].iloc[0], raw_table["session_date"].iloc[-1],
            )

        # Update the manifest after every ticker, so its progress is visible during the run.
        snapshot_manifest["tickers_failed"] = len(failed_tickers_details)
        snapshot_manifest["tickers_succeeded"] = ticker_position - len(failed_tickers_details)
        write_json_file(snapshot_manifest, manifest_file_path)

        # Be gentle with Yahoo before the next ticker.
        if ticker_position < len(active_tickers):
            time.sleep(seconds_to_wait_between_tickers)

    # STEP 4: failed tickers report.
    write_failed_tickers_report(failed_tickers_details, failed_tickers_report_path)

    # STEP 5: final status. COMPLETE only if every active ticker was saved.
    snapshot_is_complete = len(failed_tickers_details) == 0
    snapshot_manifest["status"] = "COMPLETE" if snapshot_is_complete else "INCOMPLETE"
    snapshot_manifest["failed_tickers"] = [failure["ticker"] for failure in failed_tickers_details]
    snapshot_manifest["finished_at_utc"] = current_utc_time_as_text()
    write_json_file(snapshot_manifest, manifest_file_path)

    run_logger.info(
        "Run %s finished, snapshot %s: %s (%d saved, %d failed). Failed tickers report: %s",
        run_id, snapshot_id, snapshot_manifest["status"],
        snapshot_manifest["tickers_succeeded"], snapshot_manifest["tickers_failed"],
        failed_tickers_report_path,
    )


if __name__ == "__main__":
    main()
