"""
Indicators step: builds data/marts/ from the curated layer (decisions 28 to 55 in AGENTS.md).

WHAT THIS SCRIPT DOES, IN ORDER
  1. Reads the curated manifest. Stops if it does not exist.
  2. Reads fact_bars, fact_corporate_actions (for the ex-dividend dates) and dim_date, and stops
     if they do not match the curated manifest (number of rows, snapshot_id).
  3. Builds indicator_data_report: missing days and frozen prices per ticker (information only).
  4. Calculates each indicator group one ticker at a time, over the ticker's full history, and
     writes it to '<name>.tmp'. Stops if a table does not have exactly the rows of fact_bars,
     or if the dividend adjustment of a price changes without a dividend.
  5. Builds swing_points (one row per confirmed swing high or low) and dim_indicator (one row
     per indicator column: settings, unit, price basis, warm-up).
  6. Renames all the '.tmp' files (overwrite), the marts manifest last. In data/marts/:
     indicators_trend, indicators_momentum, indicators_volatility, indicators_volume,
     indicators_structure, swing_points, dim_indicator, indicator_data_report (.parquet),
     _marts_manifest.json

WHAT THIS SCRIPT DOES NOT DO
  - Modify curated data, or keep older versions of the marts.
  - Write anything when it stops: the previous files stay as they were.

HOW TO RUN (from the project root folder, inside the venv)
    .venv/Scripts/python.exe -m src.indicators.build_marts
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.common.paths import (
    curated_folder,
    curated_manifest_file_name,
    logs_folder,
    marts_folder,
    marts_manifest_file_name,
    path_relative_to_project,
)
from src.common.run_logging import create_run_logger, current_utc_time_as_text
from src.common.settings import load_project_settings
from src.common.table_files import write_all_outputs, write_parquet, write_parquet_in_parts
from src.indicators.data_report import build_indicator_data_report, report_date_columns
from src.indicators.momentum import calculate_momentum_indicators, describe_momentum_indicators
from src.indicators.price_basis import add_adjusted_prices
from src.indicators.structure import (
    calculate_structure_indicators,
    describe_structure_indicators,
    find_swing_points,
)
from src.indicators.trend import calculate_trend_indicators, describe_trend_indicators
from src.indicators.volatility import calculate_volatility_indicators, describe_volatility_indicators
from src.indicators.volume import calculate_volume_indicators, describe_volume_indicators


class CuratedLayerNotUsable(Exception):
    """The curated layer is missing or does not match its manifest; the run must stop."""


class IndicatorTableNotComplete(Exception):
    """An indicator table does not have exactly the rows of fact_bars; the run must stop."""


# One entry per indicator group: table name -> (calculation, description of its columns).
indicator_groups: dict[str, tuple[Callable, Callable]] = {
    "indicators_trend": (calculate_trend_indicators, describe_trend_indicators),
    "indicators_momentum": (calculate_momentum_indicators, describe_momentum_indicators),
    "indicators_volatility": (calculate_volatility_indicators, describe_volatility_indicators),
    "indicators_volume": (calculate_volume_indicators, describe_volume_indicators),
    "indicators_structure": (calculate_structure_indicators, describe_structure_indicators),
}


def load_curated_layer(
    curated_input_folder: Path, curated_file_names: dict
) -> tuple[pd.DataFrame, dict[str, pd.DatetimeIndex], pd.DatetimeIndex, dict]:
    """Returns fact_bars (sorted), the ex-dividend dates per ticker, the trading days (sorted) and the curated manifest."""
    manifest_path = curated_input_folder / curated_manifest_file_name
    if not manifest_path.exists():
        raise CuratedLayerNotUsable(f"No curated manifest at {manifest_path}. Run build_curated first.")
    curated_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    fact_bars = pd.read_parquet(curated_input_folder / curated_file_names["fact_bars_file_name"])
    corporate_actions = pd.read_parquet(
        curated_input_folder / curated_file_names["fact_corporate_actions_file_name"]
    )
    dim_date = pd.read_parquet(curated_input_folder / curated_file_names["dim_date_file_name"])

    # The tables must be the ones the manifest describes.
    for table_name, table in [
        ("fact_bars", fact_bars), ("fact_corporate_actions", corporate_actions), ("dim_date", dim_date)
    ]:
        rows_in_manifest = curated_manifest["rows_per_table"][table_name]
        if len(table) != rows_in_manifest:
            raise CuratedLayerNotUsable(f"{table_name} has {len(table)} rows, its manifest says {rows_in_manifest}")
    snapshot_ids_in_bars = set(fact_bars["snapshot_id"].unique())
    if snapshot_ids_in_bars != {curated_manifest["snapshot_id"]}:
        raise CuratedLayerNotUsable(
            f"fact_bars holds snapshot(s) {sorted(snapshot_ids_in_bars)}, "
            f"its manifest says {curated_manifest['snapshot_id']}"
        )

    fact_bars["session_date"] = pd.to_datetime(fact_bars["session_date"])
    fact_bars = fact_bars.sort_values(["ticker", "session_date"], ignore_index=True)
    dividends = corporate_actions[corporate_actions["action_type"] == "dividend"]
    ex_dividend_dates_per_ticker = {
        ticker: pd.DatetimeIndex(pd.to_datetime(ticker_dividends["ex_date"]))
        for ticker, ticker_dividends in dividends.groupby("ticker")
    }
    trading_days = pd.DatetimeIndex(pd.to_datetime(dim_date["session_date"])).sort_values()
    return fact_bars, ex_dividend_dates_per_ticker, trading_days, curated_manifest


def write_indicator_table(
    fact_bars: pd.DataFrame,
    ex_dividend_dates_per_ticker: dict[str, pd.DatetimeIndex],
    calculate_group: Callable,
    indicator_settings: dict,
    file_path: Path,
) -> None:
    """Calculates one group ticker by ticker, writes it, and checks its rows against fact_bars."""
    def table_of_each_ticker() -> Iterator[pd.DataFrame]:
        for ticker, ticker_bars in fact_bars.groupby("ticker", sort=False):
            ticker_bars = add_adjusted_prices(
                ticker_bars,
                ex_dividend_dates_per_ticker.get(ticker, pd.DatetimeIndex([])),
                indicator_settings["maximum_deviation_of_adjustment_factor"],
            )
            yield calculate_group(ticker_bars, indicator_settings)

    write_parquet_in_parts(table_of_each_ticker(), ["session_date"], file_path)

    # Read back what was written: same tickers and days, in the same order (decision 41).
    written_rows = pd.read_parquet(file_path, columns=["ticker", "session_date"])
    same_rows = (
        len(written_rows) == len(fact_bars)
        and (written_rows["ticker"].to_numpy() == fact_bars["ticker"].to_numpy()).all()
        and (pd.to_datetime(written_rows["session_date"]).to_numpy() == fact_bars["session_date"].to_numpy()).all()
    )
    if not same_rows:
        raise IndicatorTableNotComplete(
            f"{file_path.name}: {len(written_rows)} rows that do not match the {len(fact_bars)} rows of fact_bars"
        )


def build_marts_layer(
    curated_input_folder: Path,
    marts_output_folder: Path,
    project_settings: dict,
    run_id: str,
    run_logger: logging.Logger,
) -> dict:
    """Runs steps 1 to 6 of the module docstring. Returns the marts manifest."""
    # Steps 1 and 2: the curated layer, checked against its manifest.
    fact_bars, ex_dividend_dates_per_ticker, trading_days, curated_manifest = load_curated_layer(
        curated_input_folder, project_settings["curated"]
    )
    run_logger.info("Curated snapshot %s: %d bars of %d tickers",
                    curated_manifest["snapshot_id"], len(fact_bars), fact_bars["ticker"].nunique())

    # Step 3: the data report (information only).
    data_report = build_indicator_data_report(fact_bars, trading_days)
    run_logger.info("Missing days: %d in %d tickers. Frozen days: %d in %d tickers",
                    data_report["missing_days"].sum(), (data_report["missing_days"] > 0).sum(),
                    data_report["frozen_days"].sum(), (data_report["frozen_days"] > 0).sum())

    # Step 4: the indicator tables. Each one is calculated only when its writer is called (step 6).
    marts_settings = project_settings["marts"]
    indicator_settings = project_settings["indicators"]
    output_writers = {}
    for table_name, (calculate_group, _) in indicator_groups.items():
        output_writers[marts_output_folder / marts_settings[f"{table_name}_file_name"]] = (
            lambda path, calculate_group=calculate_group:
                write_indicator_table(
                    fact_bars, ex_dividend_dates_per_ticker, calculate_group, indicator_settings, path
                )
        )

    # Step 5: one row per confirmed swing, and one row per indicator column.
    swing_points = pd.concat([
        find_swing_points(ticker_bars, indicator_settings["structure"]["days_on_each_side_of_a_swing"])
        for _, ticker_bars in fact_bars.groupby("ticker", sort=False)
    ], ignore_index=True)
    dim_indicator = pd.DataFrame([
        description
        for _, describe_group in indicator_groups.values()
        for description in describe_group(indicator_settings)
    ]).astype({"warm_up_in_days": "Int64"})  # whole numbers, blank allowed

    # Step 6: write everything (overwrite), manifest last.
    output_writers[marts_output_folder / marts_settings["swing_points_file_name"]] = (
        lambda path: write_parquet(swing_points, ["peak_date", "confirmation_date"], path)
    )
    output_writers[marts_output_folder / marts_settings["dim_indicator_file_name"]] = (
        lambda path: write_parquet(dim_indicator, [], path)
    )
    output_writers[marts_output_folder / marts_settings["indicator_data_report_file_name"]] = (
        lambda path: write_parquet(data_report, report_date_columns, path)
    )
    marts_manifest = {
        "snapshot_id": curated_manifest["snapshot_id"],
        "curated_run_id": curated_manifest["run_id"],
        "run_id": run_id,
        "built_at_utc": current_utc_time_as_text(),
        "rows_per_table": {
            **{table_name: len(fact_bars) for table_name in indicator_groups},
            "swing_points": len(swing_points),
            "dim_indicator": len(dim_indicator),
            "indicator_data_report": len(data_report),
        },
    }
    write_all_outputs(output_writers, marts_manifest, marts_output_folder / marts_manifest_file_name)
    return marts_manifest


def main() -> None:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    logs_folder.mkdir(parents=True, exist_ok=True)
    run_logger = create_run_logger("build_marts", logs_folder / f"indicators_run_{run_id}.log")
    run_logger.info("Indicators run %s started", run_id)
    try:
        marts_manifest = build_marts_layer(
            curated_folder, marts_folder, load_project_settings(), run_id, run_logger
        )
    except Exception:
        run_logger.exception("Indicators run %s STOPPED. The previous marts files were not replaced.", run_id)
        raise
    run_logger.info("Indicators run %s finished from snapshot %s: %s. Output: %s",
                    run_id, marts_manifest["snapshot_id"], marts_manifest["rows_per_table"],
                    path_relative_to_project(marts_folder))


if __name__ == "__main__":
    main()
