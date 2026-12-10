"""
Transform step: builds the curated layer (and the quarantine) from the latest COMPLETE
raw snapshot (step 2.6; decisions 17 to 25 in AGENTS.md).

WHAT THIS SCRIPT DOES, IN ORDER
  1. Loads config/settings.yaml and config/quality_rules.yaml, and stops if the check ids in
     the YAML differ from the checks implemented in src/quality/quality_checks.py.
  2. Finds the latest COMPLETE snapshot (check F01) and reads config/universe.csv.
  3. Builds the NYSE trading days from the fixed calendar start to the snapshot's last session.
  4. For each SAVED ticker of the manifest:
       a. file-level checks F02 to F04: any failure STOPS the run (decision 20),
       b. row checks R01 to R15, R17, R18 and D01: a row failing ANY check goes to quarantine
          (decision 18), with every raw column plus the failed check ids and reasons,
       c. a passing row feeds fact_bars and, when it carries a dividend or split,
          fact_corporate_actions (one row per non-zero value, decision 21).
  5. Builds dim_instrument (every row of universe.csv) and dim_date (NYSE trading days).
  6. Reconciliation: rows read == fact_bars rows + quarantined rows, otherwise STOP.
  7. Writes every output as '<name>.tmp' first, then renames them all (overwrite), the
     curated manifest last:
       data/curated/fact_bars.parquet, fact_corporate_actions.parquet,
       dim_instrument.parquet, dim_date.parquet, _curated_manifest.json
       data/quarantine/quarantined_rows.csv (always written; header only if empty)

WHAT THIS SCRIPT DOES NOT DO
  - Modify raw data, calculate indicators, or keep older curated versions (decision 22).
  - Keep extra raw columns yfinance might add: they stay in raw (and in quarantine rows),
    but are not part of fact_bars.
  - Write anything when it stops: the previous curated files stay as they were.

HOW TO RUN (from the project root folder, inside the venv)
    .venv/Scripts/python.exe -m src.transform.build_curated
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.common.files import write_json_file
from src.common.paths import (
    curated_folder,
    logs_folder,
    path_relative_to_project,
    quality_rules_file_path,
    quarantine_folder,
    raw_dataset_folder,
    universe_csv_file_path,
)
from src.common.run_logging import create_run_logger, current_utc_time_as_text
from src.common.settings import load_project_settings
from src.common.snapshots import find_latest_complete_snapshot_folder
from src.common.trading_calendar import trading_days_as_text
from src.common.universe import load_universe_table, select_active_tickers
from src.quality.quality_checks import (
    check_required_columns_or_fail_f04,
    check_row_count_or_fail_f03,
    find_failing_rows_per_check,
    load_quality_rules,
    read_ticker_file_or_fail_f02,
    readable_reason_per_check,
    required_columns,
    verify_rules_match_implemented_checks,
)

price_columns = ["open", "high", "low", "close", "adj_close"]
quarantine_added_columns = ["snapshot_id", "failed_check_ids", "failure_reasons", "quarantined_at_utc"]
accepted_added_on_formats = ["%Y-%m-%d", "%d/%m/%Y"]  # decision 25: ISO, or Excel's local format


class ReconciliationFailure(Exception):
    """Rows were lost or duplicated between raw and curated + quarantine; the run must stop."""


# =============================================================================
# DIMENSIONS
# =============================================================================

def parse_added_on_date(added_on_text: str, symbol: str) -> pd.Timestamp:
    """Accepts YYYY-MM-DD or DD/MM/YYYY (decision 25); anything else stops the run."""
    for date_format in accepted_added_on_formats:
        parsed_date = pd.to_datetime(added_on_text, format=date_format, errors="coerce")
        if pd.notna(parsed_date):
            return parsed_date
    raise ValueError(f"universe.csv: added_on '{added_on_text}' of {symbol} is neither YYYY-MM-DD nor DD/MM/YYYY")


def build_dim_instrument(universe_table: pd.DataFrame) -> pd.DataFrame:
    """Every row of universe.csv (inactive tickers included), with typed active and added_on."""
    dim_instrument = universe_table.copy().reset_index(drop=True)
    active_texts = dim_instrument["active"].str.upper()
    unexpected_active_values = sorted(set(active_texts) - {"TRUE", "FALSE"})
    if unexpected_active_values:
        raise ValueError(f"universe.csv: 'active' must be TRUE or FALSE, found {unexpected_active_values}")
    dim_instrument["active"] = active_texts == "TRUE"
    dim_instrument["added_on"] = [
        parse_added_on_date(added_on_text, symbol)
        for added_on_text, symbol in zip(dim_instrument["added_on"], dim_instrument["symbol"])
    ]
    dim_instrument["added_on"] = pd.to_datetime(dim_instrument["added_on"])
    return dim_instrument


def build_dim_date(trading_days_text_sorted: list[str]) -> pd.DataFrame:
    """One row per NYSE trading day."""
    session_dates = pd.to_datetime(pd.Series(trading_days_text_sorted, dtype=str), format="%Y-%m-%d")
    return pd.DataFrame({
        "session_date": session_dates,
        "year": session_dates.dt.year.astype("int16"),
        "quarter": session_dates.dt.quarter.astype("int8"),
        "month": session_dates.dt.month.astype("int8"),
        "day": session_dates.dt.day.astype("int8"),
        "weekday": session_dates.dt.day_name(),
        "iso_week": session_dates.dt.isocalendar().week.astype("int8"),
    })


# =============================================================================
# ONE TICKER: CHECK AND SPLIT
# =============================================================================

def check_and_split_one_ticker(
    raw_file_path: Path,
    ticker_symbol: str,
    rows_in_manifest: int,
    snapshot_id: str,
    active_tickers: set[str],
    expected_source_name: str,
    trading_days_text: set[str],
    quality_rules: dict,
    reason_per_check: dict[str, str],
    quarantined_at_utc: str,
) -> dict:
    """
    Returns the ticker's passing bars, corporate actions, quarantined rows and the number of
    failures per check. Raises FileLevelCheckFailure if F02, F03 or F04 fails.
    """
    # File-level checks (stop the run on failure).
    raw_records = read_ticker_file_or_fail_f02(raw_file_path, ticker_symbol)
    check_row_count_or_fail_f03(raw_records, rows_in_manifest, ticker_symbol)
    check_required_columns_or_fail_f04(raw_records, required_columns(quality_rules), ticker_symbol)

    # Row checks: one boolean Series per check, True where the row fails.
    failing_rows_per_check = find_failing_rows_per_check(
        raw_records, ticker_symbol, active_tickers, expected_source_name, trading_days_text, quality_rules
    )
    row_fails_any_check = pd.concat(failing_rows_per_check, axis=1).any(axis=1)
    row_passes_every_check = ~row_fails_any_check

    # Quarantine: the raw row exactly as stored, plus why it failed.
    quarantined_rows = []
    for row_position in row_fails_any_check[row_fails_any_check].index:
        failed_check_ids = [
            check_id for check_id, failing_rows in failing_rows_per_check.items() if failing_rows[row_position]
        ]
        quarantined_rows.append({
            **raw_records[row_position],
            "snapshot_id": snapshot_id,
            "failed_check_ids": ";".join(failed_check_ids),
            "failure_reasons": " | ".join(reason_per_check[check_id] for check_id in failed_check_ids),
            "quarantined_at_utc": quarantined_at_utc,
        })

    # Passing rows: every value already has the right JSON type, so the conversions are safe.
    passing_records = [raw_records[position] for position in row_passes_every_check[row_passes_every_check].index]
    passing_table = pd.DataFrame.from_records(
        passing_records,
        columns=["ticker", "session_date", *price_columns, "volume", "dividends", "stock_splits"],
    )
    fact_bars_part = pd.DataFrame({
        "ticker": passing_table["ticker"].astype(str),
        "session_date": pd.to_datetime(passing_table["session_date"], format="%Y-%m-%d"),
        **{price_column: passing_table[price_column].astype("float64") for price_column in price_columns},
        "volume": passing_table["volume"].astype("int64"),
        "snapshot_id": snapshot_id,
    })

    # Corporate actions: one row per non-zero dividend or split (long format).
    corporate_action_parts = []
    for raw_column_name, action_type in [("dividends", "dividend"), ("stock_splits", "split")]:
        action_values = passing_table[raw_column_name].astype("float64")
        rows_with_action = action_values != 0
        corporate_action_parts.append(pd.DataFrame({
            "ticker": fact_bars_part.loc[rows_with_action, "ticker"],
            "ex_date": fact_bars_part.loc[rows_with_action, "session_date"],
            "action_type": action_type,
            "value": action_values[rows_with_action],
            "snapshot_id": snapshot_id,
        }))

    return {
        "rows_read": len(raw_records),
        "fact_bars_part": fact_bars_part,
        "corporate_actions_part": pd.concat(corporate_action_parts, ignore_index=True),
        "quarantined_rows": quarantined_rows,
        "failures_per_check": {
            check_id: int(failing_rows.sum()) for check_id, failing_rows in failing_rows_per_check.items()
        },
    }


# =============================================================================
# WRITING: everything to '.tmp' first, then all renamed (manifest last)
# =============================================================================

def write_parquet(table_to_write: pd.DataFrame, date_column_names: list[str], file_path: Path) -> None:
    """Writes a table as Parquet; the given columns are stored as dates (no time part)."""
    arrow_table = pa.Table.from_pandas(table_to_write, preserve_index=False)
    for date_column_name in date_column_names:
        column_position = arrow_table.schema.get_field_index(date_column_name)
        arrow_table = arrow_table.set_column(
            column_position, date_column_name, arrow_table.column(date_column_name).cast(pa.date32())
        )
    pq.write_table(arrow_table, file_path)


def write_all_outputs(writers_per_final_path: dict[Path, callable], curated_manifest: dict, manifest_path: Path) -> None:
    """
    Phase 1 writes every output to '<name>.tmp'; phase 2 renames them all; the curated
    manifest is written last, so it only ever describes a fully written curated layer.
    """
    temporary_paths = {
        final_path: final_path.with_name(final_path.name + ".tmp") for final_path in writers_per_final_path
    }
    try:
        for final_path, write_output in writers_per_final_path.items():
            final_path.parent.mkdir(parents=True, exist_ok=True)
            write_output(temporary_paths[final_path])
    except Exception:
        for temporary_path in temporary_paths.values():
            temporary_path.unlink(missing_ok=True)
        raise
    for final_path, temporary_path in temporary_paths.items():
        os.replace(temporary_path, final_path)
    write_json_file(curated_manifest, manifest_path)


# =============================================================================
# THE WHOLE TRANSFORM
# =============================================================================

def build_curated_layer(
    dataset_snapshots_folder: Path,
    universe_csv_path: Path,
    curated_output_folder: Path,
    quarantine_output_folder: Path,
    project_settings: dict,
    quality_rules: dict,
    run_id: str,
    run_logger: logging.Logger,
) -> dict:
    """Runs steps 1 to 7 of the module docstring. Returns the curated manifest."""
    # Step 1: the YAML and the code must declare the same checks.
    verify_rules_match_implemented_checks(quality_rules)
    reason_per_check = readable_reason_per_check(quality_rules)

    # Step 2: latest COMPLETE snapshot (F01) and the universe.
    snapshot_folder, snapshot_manifest = find_latest_complete_snapshot_folder(dataset_snapshots_folder)
    snapshot_id = snapshot_manifest["snapshot_id"]
    saved_tickers = sorted(
        ticker_symbol for ticker_symbol, ticker_result in snapshot_manifest["per_ticker_results"].items()
        if ticker_result["status"] == "SAVED"
    )
    universe_table = load_universe_table(universe_csv_path)
    active_tickers = set(select_active_tickers(universe_table))
    run_logger.info("Snapshot %s: %d saved tickers; %d active tickers in universe.csv",
                    snapshot_id, len(saved_tickers), len(active_tickers))

    # Step 3: trading calendar, from the fixed start to the snapshot's last session.
    calendar_settings = project_settings["calendar"]
    last_session_date_in_snapshot = max(
        snapshot_manifest["per_ticker_results"][ticker_symbol]["last_session_date"] for ticker_symbol in saved_tickers
    )
    trading_days_text_sorted = trading_days_as_text(
        calendar_settings["exchange_calendar_name"],
        calendar_settings["calendar_start_date"],
        last_session_date_in_snapshot,
    )
    trading_days_text = set(trading_days_text_sorted)

    # Step 4: every ticker, checked then split.
    quarantined_at_utc = current_utc_time_as_text()
    fact_bars_parts, corporate_actions_parts, all_quarantined_rows = [], [], []
    failures_per_check = {check_id: 0 for check_id in reason_per_check}
    rows_read_total = 0
    for ticker_position, ticker_symbol in enumerate(saved_tickers, start=1):
        ticker_outcome = check_and_split_one_ticker(
            snapshot_folder / f"{ticker_symbol}.ndjson.gz",
            ticker_symbol,
            snapshot_manifest["per_ticker_results"][ticker_symbol]["rows_saved"],
            snapshot_id,
            active_tickers,
            project_settings["source"]["data_source_name"],
            trading_days_text,
            quality_rules,
            reason_per_check,
            quarantined_at_utc,
        )
        rows_read_total += ticker_outcome["rows_read"]
        fact_bars_parts.append(ticker_outcome["fact_bars_part"])
        corporate_actions_parts.append(ticker_outcome["corporate_actions_part"])
        all_quarantined_rows.extend(ticker_outcome["quarantined_rows"])
        for check_id, failure_count in ticker_outcome["failures_per_check"].items():
            failures_per_check[check_id] += failure_count
        if ticker_outcome["quarantined_rows"]:
            run_logger.warning("%s: %d rows quarantined", ticker_symbol, len(ticker_outcome["quarantined_rows"]))
        if ticker_position % 50 == 0 or ticker_position == len(saved_tickers):
            run_logger.info("[%d/%d] tickers checked", ticker_position, len(saved_tickers))

    fact_bars = pd.concat(fact_bars_parts, ignore_index=True).sort_values(
        ["ticker", "session_date"], ignore_index=True
    )
    fact_corporate_actions = pd.concat(corporate_actions_parts, ignore_index=True).sort_values(
        ["ticker", "ex_date", "action_type"], ignore_index=True
    )

    # Step 5: dimensions.
    dim_instrument = build_dim_instrument(universe_table)
    dim_date = build_dim_date(trading_days_text_sorted)

    # Step 6: reconciliation. Every raw row is in exactly one place.
    if rows_read_total != len(fact_bars) + len(all_quarantined_rows):
        raise ReconciliationFailure(
            f"rows read {rows_read_total} != fact_bars {len(fact_bars)} + quarantined {len(all_quarantined_rows)}"
        )

    # Step 7: write everything (overwrite), manifest last.
    raw_columns_in_quarantine = required_columns(quality_rules) + sorted(
        {column for row in all_quarantined_rows for column in row}
        - set(required_columns(quality_rules)) - set(quarantine_added_columns)
    )
    quarantine_table = pd.DataFrame(all_quarantined_rows, columns=raw_columns_in_quarantine + quarantine_added_columns)

    curated_file_names = project_settings["curated"]
    output_writers = {
        curated_output_folder / curated_file_names["fact_bars_file_name"]:
            lambda path: write_parquet(fact_bars, ["session_date"], path),
        curated_output_folder / curated_file_names["fact_corporate_actions_file_name"]:
            lambda path: write_parquet(fact_corporate_actions, ["ex_date"], path),
        curated_output_folder / curated_file_names["dim_instrument_file_name"]:
            lambda path: write_parquet(dim_instrument, ["added_on"], path),
        curated_output_folder / curated_file_names["dim_date_file_name"]:
            lambda path: write_parquet(dim_date, ["session_date"], path),
        quarantine_output_folder / project_settings["quarantine"]["quarantined_rows_file_name"]:
            lambda path: quarantine_table.to_csv(path, index=False, encoding="utf-8-sig"),
    }
    curated_manifest = {
        "snapshot_id": snapshot_id,
        "run_id": run_id,
        "built_at_utc": current_utc_time_as_text(),
        "tickers_processed": len(saved_tickers),
        "rows_read_from_raw": rows_read_total,
        "rows_per_table": {
            "fact_bars": len(fact_bars),
            "fact_corporate_actions": len(fact_corporate_actions),
            "dim_instrument": len(dim_instrument),
            "dim_date": len(dim_date),
        },
        "quarantined_rows": len(all_quarantined_rows),
        "failures_per_check": failures_per_check,
    }
    write_all_outputs(output_writers, curated_manifest, curated_output_folder / "_curated_manifest.json")
    return curated_manifest


def main() -> None:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    logs_folder.mkdir(parents=True, exist_ok=True)
    run_logger = create_run_logger("build_curated", logs_folder / f"transform_run_{run_id}.log")
    run_logger.info("Transform run %s started", run_id)

    project_settings = load_project_settings()
    try:
        curated_manifest = build_curated_layer(
            raw_dataset_folder(project_settings["source"]["data_source_name"], project_settings["source"]["dataset_name"]),
            universe_csv_file_path,
            curated_folder,
            quarantine_folder,
            project_settings,
            load_quality_rules(quality_rules_file_path),
            run_id,
            run_logger,
        )
    except Exception:
        run_logger.exception("Transform run %s STOPPED. The previous curated files were not replaced.", run_id)
        raise

    run_logger.info(
        "Transform run %s finished from snapshot %s: %d rows read, %s, %d quarantined. Output: %s",
        run_id, curated_manifest["snapshot_id"], curated_manifest["rows_read_from_raw"],
        curated_manifest["rows_per_table"], curated_manifest["quarantined_rows"],
        path_relative_to_project(curated_folder),
    )


if __name__ == "__main__":
    main()
