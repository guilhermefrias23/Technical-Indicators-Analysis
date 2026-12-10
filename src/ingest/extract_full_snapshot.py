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
  5. Flags STALE tickers (informational only): a saved ticker whose last session is older
     than the most recent last session of all saved tickers of this snapshot
     (typically a delisting). Recorded in the manifest; the file is kept.
  6. Marks the snapshot as COMPLETE (every ticker succeeded) or INCOMPLETE.
     Only COMPLETE snapshots are meant to be used by later steps.
     STALE tickers do not change this status.

WHAT THIS SCRIPT DOES NOT DO
  - Transform the data, build curated tables or calculate indicators.
  - Delete snapshots of other days or any log file (that belongs to the future
    house-cleaning process).

HOW TO RUN (from the project root folder, inside the venv)
    .venv/Scripts/python.exe -m src.ingest.extract_full_snapshot

Settings live in config/settings.yaml (sections 'source' and 'ingest').
Shared helpers live in src/common/.
The only network traffic is yfinance talking to Yahoo Finance from this machine.
"""

from __future__ import annotations

import logging
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

from src.common.files import write_json_file, write_via_temporary_file
from src.common.paths import logs_folder, raw_dataset_folder, universe_csv_file_path
from src.common.run_logging import create_run_logger, current_utc_time_as_text
from src.common.settings import load_project_settings
from src.common.universe import load_universe_table, select_active_tickers


# =============================================================================
# SETTINGS (read from config/settings.yaml; change them there)
# =============================================================================

project_settings = load_project_settings()

# Name of the data source, written into every record and into the folder path.
data_source_name = project_settings["source"]["data_source_name"]

# Name of the dataset, written into the folder path (daily price bars).
dataset_name = project_settings["source"]["dataset_name"]

# Maximum number of download attempts per ticker before giving up and moving on.
maximum_download_attempts_per_ticker = project_settings["ingest"]["maximum_download_attempts_per_ticker"]

# Waiting time after a failed attempt grows with each attempt:
# attempt 1 -> 5 s, attempt 2 -> 10 s, attempt 3 -> 15 s ... capped at 60 s.
seconds_to_wait_per_failed_attempt = project_settings["ingest"]["seconds_to_wait_per_failed_attempt"]
maximum_seconds_to_wait_between_attempts = project_settings["ingest"]["maximum_seconds_to_wait_between_attempts"]

# Pause between two tickers, so we stay gentle with Yahoo and avoid throttling.
seconds_to_wait_between_tickers = project_settings["ingest"]["seconds_to_wait_between_tickers"]

# Folder holding every snapshot of this dataset.
dataset_snapshots_folder = raw_dataset_folder(data_source_name, dataset_name)


# =============================================================================
# STEP 3a: DOWNLOAD ONE TICKER (WITH RETRIES)
# (Step 1, reading the tickers, uses src/common/universe.py)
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
    write_via_temporary_file(
        destination_file_path,
        lambda temporary_file_path: raw_table.to_json(
            temporary_file_path,
            orient="records",
            lines=True,
            force_ascii=False,
            double_precision=10,
            compression="gzip",  # must be explicit: the '.tmp' name hides the '.gz' extension
        ),
    )


# =============================================================================
# STEPS 2, 4 AND 5: SNAPSHOT MANIFEST AND FAILED-TICKERS REPORT
# (the manifest is written with write_json_file from src/common/files.py)
# =============================================================================

def write_failed_tickers_report(failed_tickers_details: list[dict], report_file_path: Path) -> None:
    """
    Writes the failed tickers to a CSV file you can open in Excel.
    The file is always written, even when nothing failed (then it only has the header),
    so you can see that the run reached the end.
    """
    report_columns = ["ticker", "error_type", "error_message", "attempts_made", "failed_at_utc"]
    failed_tickers_table = pd.DataFrame(failed_tickers_details, columns=report_columns)
    failed_tickers_table.to_csv(report_file_path, index=False, encoding="utf-8-sig")


def find_stale_tickers(per_ticker_results: dict) -> tuple[str | None, list[str]]:
    """
    Looks only at THIS snapshot (no comparison with earlier snapshots).

    Returns:
      - the most recent last_session_date among the SAVED tickers (None if none saved),
      - the SAVED tickers whose last_session_date is older than it (sorted).
    A stale ticker usually means a delisting (e.g. TECH and AES in snapshot 20261210).
    """
    last_session_date_per_saved_ticker = {
        ticker_symbol: ticker_result["last_session_date"]
        for ticker_symbol, ticker_result in per_ticker_results.items()
        if ticker_result["status"] == "SAVED"
    }
    if not last_session_date_per_saved_ticker:
        return None, []
    # Dates are YYYY-MM-DD text, so text order is date order.
    most_recent_session_date = max(last_session_date_per_saved_ticker.values())
    stale_tickers = sorted(
        ticker_symbol
        for ticker_symbol, last_session_date in last_session_date_per_saved_ticker.items()
        if last_session_date < most_recent_session_date
    )
    return most_recent_session_date, stale_tickers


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
    expected_parent_folder = dataset_snapshots_folder.resolve()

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

    snapshot_folder = dataset_snapshots_folder / f"snapshot_id={snapshot_id}"
    logs_folder.mkdir(parents=True, exist_ok=True)

    manifest_file_path = snapshot_folder / "_manifest.json"
    run_log_file_path = logs_folder / f"extraction_run_{run_id}.log"
    failed_tickers_report_path = logs_folder / f"failed_tickers_{run_id}.csv"

    run_logger = create_run_logger("extract_full_snapshot", run_log_file_path)
    run_logger.info("Run %s started for snapshot %s. Output folder: %s", run_id, snapshot_id, snapshot_folder)

    # STEP 1: read the tickers. Done BEFORE clearing the snapshot folder, so a broken
    # universe.csv stops the run without deleting today's existing snapshot.
    active_tickers = select_active_tickers(load_universe_table(universe_csv_file_path))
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
        "most_recent_session_date": None,
        "stale_tickers": [],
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

    # STEP 5: stale tickers (informational, does not change the snapshot status).
    most_recent_session_date, stale_tickers = find_stale_tickers(snapshot_manifest["per_ticker_results"])
    snapshot_manifest["most_recent_session_date"] = most_recent_session_date
    snapshot_manifest["stale_tickers"] = stale_tickers
    for ticker_symbol, ticker_result in snapshot_manifest["per_ticker_results"].items():
        if ticker_result["status"] == "SAVED":
            ticker_result["data_status"] = "STALE" if ticker_symbol in stale_tickers else "CURRENT"
    for ticker_symbol in stale_tickers:
        run_logger.warning(
            "%s: STALE, last session %s while the snapshot's most recent session is %s "
            "(possible delisting; check it and update universe.csv if needed)",
            ticker_symbol,
            snapshot_manifest["per_ticker_results"][ticker_symbol]["last_session_date"],
            most_recent_session_date,
        )

    # STEP 6: final status. COMPLETE only if every active ticker was saved.
    snapshot_is_complete = len(failed_tickers_details) == 0
    snapshot_manifest["status"] = "COMPLETE" if snapshot_is_complete else "INCOMPLETE"
    snapshot_manifest["failed_tickers"] = [failure["ticker"] for failure in failed_tickers_details]
    snapshot_manifest["finished_at_utc"] = current_utc_time_as_text()
    write_json_file(snapshot_manifest, manifest_file_path)

    run_logger.info(
        "Run %s finished, snapshot %s: %s (%d saved, %d failed, %d stale). Failed tickers report: %s",
        run_id, snapshot_id, snapshot_manifest["status"],
        snapshot_manifest["tickers_succeeded"], snapshot_manifest["tickers_failed"], len(stale_tickers),
        failed_tickers_report_path,
    )


if __name__ == "__main__":
    main()
