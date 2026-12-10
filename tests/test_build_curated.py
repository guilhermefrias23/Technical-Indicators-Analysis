"""End-to-end tests of src/transform/build_curated.py on a small made-up snapshot."""

from __future__ import annotations

import gzip
import json
import logging

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.common.paths import quality_rules_file_path
from src.common.settings import load_project_settings
from src.quality.quality_checks import FileLevelCheckFailure, load_quality_rules
from src.transform.build_curated import build_curated_layer

test_logger = logging.getLogger("test_build_curated")


def bar(ticker: str, session_date: str, dividends: float = 0.0, stock_splits: float = 0.0) -> dict:
    return {
        "ticker": ticker, "session_date": session_date,
        "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5, "adj_close": 10.4,
        "volume": 1000, "dividends": dividends, "stock_splits": stock_splits,
        "source": "yfinance", "fetched_at_utc": "2026-12-10T10:00:00Z",
    }


@pytest.fixture
def project(tmp_path):
    """A snapshot with AAPL (3 rows, one on a Saturday) and MSFT (1 row), plus universe.csv."""
    rows_per_ticker = {
        "AAPL": [bar("AAPL", "2026-12-08", dividends=0.25, stock_splits=2.0), bar("AAPL", "2026-12-09"),
                 bar("AAPL", "2026-12-12")],
        "MSFT": [bar("MSFT", "2026-12-08")],
    }
    snapshot_folder = tmp_path / "raw" / "snapshot_id=20261210"
    snapshot_folder.mkdir(parents=True)
    for ticker, rows in rows_per_ticker.items():
        with gzip.open(snapshot_folder / f"{ticker}.ndjson.gz", "wt", encoding="utf-8") as ticker_file:
            ticker_file.writelines(json.dumps(row) + "\n" for row in rows)
    manifest = {
        "snapshot_id": "20261210", "status": "COMPLETE",
        "per_ticker_results": {
            ticker: {"status": "SAVED", "rows_saved": len(rows), "last_session_date": "2026-12-09"}
            for ticker, rows in rows_per_ticker.items()
        },
    }
    (snapshot_folder / "_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    universe_csv_path = tmp_path / "universe.csv"
    universe_csv_path.write_text(
        "symbol,name,sector,subsector,active,added_on\n"
        "AAPL,Apple,IT,Hardware,TRUE,2026-11-27\n"
        "MSFT,Microsoft,IT,Software,TRUE,27/11/2026\n"
        "TECH,Bio-Techne,Health Care,Tools,FALSE,27/11/2026\n",
        encoding="utf-8-sig",
    )
    return {
        "dataset_snapshots_folder": tmp_path / "raw",
        "universe_csv_path": universe_csv_path,
        "curated_output_folder": tmp_path / "curated",
        "quarantine_output_folder": tmp_path / "quarantine",
        "project_settings": load_project_settings(),
        "quality_rules": load_quality_rules(quality_rules_file_path),
        "run_id": "TESTRUN",
        "run_logger": test_logger,
    }


def test_build_splits_rows_into_bars_actions_and_quarantine(project):
    curated_manifest = build_curated_layer(**project)
    curated_folder, quarantine_folder = project["curated_output_folder"], project["quarantine_output_folder"]

    # Reconciliation: 4 rows read = 3 bars + 1 quarantined (the Saturday row).
    assert curated_manifest["rows_read_from_raw"] == 4
    assert curated_manifest["rows_per_table"]["fact_bars"] == 3
    quarantined_rows = pd.read_csv(quarantine_folder / "quarantined_rows.csv", encoding="utf-8-sig")
    assert quarantined_rows["session_date"].tolist() == ["2026-12-12"]
    assert "R17" in quarantined_rows["failed_check_ids"][0].split(";")

    # A dividend and a split on the same day give two corporate-action rows.
    corporate_actions = pd.read_parquet(curated_folder / "fact_corporate_actions.parquet")
    assert corporate_actions[["ticker", "action_type", "value"]].values.tolist() == [
        ["AAPL", "dividend", 0.25], ["AAPL", "split", 2.0],
    ]

    # Dates are stored as dates; added_on accepted in both formats; inactive tickers kept.
    assert pq.read_schema(curated_folder / "fact_bars.parquet").field("session_date").type == pa.date32()
    dim_instrument = pd.read_parquet(curated_folder / "dim_instrument.parquet")
    assert dim_instrument["active"].tolist() == [True, True, False]
    assert {str(added_on) for added_on in dim_instrument["added_on"]} == {"2026-11-27"}
    assert (curated_folder / "_curated_manifest.json").is_file()


def test_empty_quarantine_still_writes_the_header(project):
    snapshot_folder = project["dataset_snapshots_folder"] / "snapshot_id=20261210"
    manifest = json.loads((snapshot_folder / "_manifest.json").read_text(encoding="utf-8"))
    with gzip.open(snapshot_folder / "AAPL.ndjson.gz", "wt", encoding="utf-8") as aapl_file:
        aapl_file.write(json.dumps(bar("AAPL", "2026-12-08")) + "\n")
    manifest["per_ticker_results"]["AAPL"]["rows_saved"] = 1
    (snapshot_folder / "_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    build_curated_layer(**project)
    quarantine_text = (project["quarantine_output_folder"] / "quarantined_rows.csv").read_text(encoding="utf-8-sig")
    assert quarantine_text.strip().splitlines()[0].startswith("ticker,session_date")
    assert len(quarantine_text.strip().splitlines()) == 1


def test_file_level_failure_stops_the_run_and_writes_nothing(project):
    snapshot_folder = project["dataset_snapshots_folder"] / "snapshot_id=20261210"
    manifest = json.loads((snapshot_folder / "_manifest.json").read_text(encoding="utf-8"))
    manifest["per_ticker_results"]["MSFT"]["rows_saved"] = 99  # F03: row count differs from the manifest
    (snapshot_folder / "_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(FileLevelCheckFailure, match="F03"):
        build_curated_layer(**project)
    assert not project["curated_output_folder"].exists()
    assert not project["quarantine_output_folder"].exists()
