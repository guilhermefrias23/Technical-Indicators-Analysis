"""End-to-end tests of src/indicators/build_marts.py on a small made-up curated layer."""

from __future__ import annotations

import json
import logging

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.common.settings import load_project_settings
from src.indicators import build_marts
from src.indicators.build_marts import CuratedLayerNotUsable, IndicatorTableNotComplete, build_marts_layer

test_logger = logging.getLogger("test_build_marts")

trading_days = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"]


def bar(ticker: str, session_date: str, price: float, price_range: float = 0.0) -> dict:
    return {
        "ticker": ticker, "session_date": session_date, "open": price, "high": price + price_range,
        "low": price, "close": price, "adj_close": price, "volume": 100, "snapshot_id": "20261210",
    }


@pytest.fixture
def curated(tmp_path):
    """
    AAA: a bar on every trading day, always moving.
    BBB: starts on 2 Dec; misses 4 and 7 Dec; frozen on 3 and 8 Dec (8 Dec follows 3 Dec).
    """
    fact_bars = pd.DataFrame(
        [bar("AAA", day, 10.0 + position, 1.0) for position, day in enumerate(trading_days)]
        + [bar("BBB", day, 20.0) for day in ["2026-12-02", "2026-12-03", "2026-12-08"]]
    )
    folder = tmp_path / "curated"
    folder.mkdir()
    fact_bars.to_parquet(folder / "fact_bars.parquet", index=False)
    # AAA paid a dividend on 3 Dec whose adjustment is too small to see here.
    pd.DataFrame({
        "ticker": ["AAA", "AAA"], "ex_date": ["2026-12-03", "2026-12-04"],
        "action_type": ["dividend", "split"], "value": [0.000001, 2.0],
    }).to_parquet(folder / "fact_corporate_actions.parquet", index=False)
    pd.DataFrame({"session_date": trading_days}).to_parquet(folder / "dim_date.parquet", index=False)
    write_manifest(folder, {"fact_bars": len(fact_bars), "dim_date": len(trading_days)})
    return folder


def write_manifest(folder, rows_per_table: dict, snapshot_id: str = "20261210") -> None:
    rows_per_table = {"fact_corporate_actions": 2} | rows_per_table
    manifest = {"snapshot_id": snapshot_id, "run_id": "curated-run", "rows_per_table": rows_per_table}
    (folder / "_curated_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def run(curated_folder, marts_folder) -> dict:
    return build_marts_layer(curated_folder, marts_folder, load_project_settings(), "marts-run", test_logger)


def test_report_counts_missing_and_frozen_days(curated, tmp_path):
    manifest = run(curated, tmp_path / "marts")
    report_path = tmp_path / "marts" / "indicator_data_report.parquet"
    report = pd.read_parquet(report_path).set_index("ticker")

    assert report.loc["AAA", ["available_days", "missing_days", "longest_gap_in_days", "frozen_days"]].tolist() == [6, 0, 0, 0]
    assert pd.isna(report.loc["AAA", "last_missing_date"])
    assert pd.isna(report.loc["AAA", "longest_frozen_stretch_start"])

    # Days before the ticker's first bar are not missing days.
    assert report.loc["BBB", ["available_days", "missing_days", "longest_gap_in_days"]].tolist() == [3, 2, 2]
    assert str(report.loc["BBB", "last_missing_date"]) == "2026-12-07"
    assert report.loc["BBB", ["frozen_days", "longest_frozen_stretch_in_days"]].tolist() == [2, 2]
    assert str(report.loc["BBB", "longest_frozen_stretch_start"]) == "2026-12-03"
    assert str(report.loc["BBB", "longest_frozen_stretch_end"]) == "2026-12-08"

    assert pq.read_schema(report_path).field("last_missing_date").type == pa.date32()
    assert manifest["snapshot_id"] == "20261210" and manifest["curated_run_id"] == "curated-run"
    assert manifest["rows_per_table"] == {
        "indicators_trend": 9, "indicators_momentum": 9, "indicators_volatility": 9,
        "indicators_volume": 9, "indicators_structure": 9, "swing_points": 0, "dim_indicator": 48, "indicator_data_report": 2,
    }


@pytest.mark.parametrize("group", ["trend", "momentum", "volatility", "volume", "structure"])
def test_indicator_tables_match_fact_bars_and_dim_indicator(curated, tmp_path, group):
    run(curated, tmp_path / "marts")
    table_path = tmp_path / "marts" / f"indicators_{group}.parquet"
    indicator_table = pd.read_parquet(table_path)
    fact_bars = pd.read_parquet(curated / "fact_bars.parquet")
    dim_indicator = pd.read_parquet(tmp_path / "marts" / "dim_indicator.parquet")

    dim_indicator = dim_indicator[dim_indicator["indicator_group"] == group]
    assert indicator_table["ticker"].tolist() == fact_bars["ticker"].tolist()
    assert indicator_table["session_date"].astype(str).tolist() == fact_bars["session_date"].tolist()
    assert indicator_table.columns.tolist() == ["ticker", "session_date"] + dim_indicator["column_name"].tolist()
    assert pq.read_schema(table_path).field("session_date").type == pa.date32()


def test_swing_points_are_written_with_dates(curated, tmp_path):
    # AAA rises to a peak on its 11th day and falls for 10 days, so one swing high is confirmed.
    days = pd.bdate_range("2026-11-02", periods=21).strftime("%Y-%m-%d").tolist()
    prices = [10.0 + min(position, 20 - position) for position in range(21)]
    fact_bars = pd.DataFrame([bar("AAA", day, price, 1.0) for day, price in zip(days, prices)])
    fact_bars.to_parquet(curated / "fact_bars.parquet", index=False)
    pd.DataFrame({"session_date": days}).to_parquet(curated / "dim_date.parquet", index=False)
    write_manifest(curated, {"fact_bars": 21, "dim_date": 21})
    manifest = run(curated, tmp_path / "marts")

    swing_points_path = tmp_path / "marts" / "swing_points.parquet"
    assert manifest["rows_per_table"]["swing_points"] == 1
    assert pd.read_parquet(swing_points_path).astype(str).iloc[0].tolist() == ["AAA", "high", "21.0", days[10], days[20]]
    for date_column in ["peak_date", "confirmation_date"]:
        assert pq.read_schema(swing_points_path).field(date_column).type == pa.date32()


def test_stops_and_keeps_the_previous_files_when_rows_are_lost(curated, tmp_path, monkeypatch):
    marts_folder = tmp_path / "marts"
    run(curated, marts_folder)
    contents_before = {path.name: path.read_bytes() for path in marts_folder.iterdir()}

    calculate_group, describe_group = build_marts.indicator_groups["indicators_trend"]
    loses_a_row = lambda ticker_bars, settings: calculate_group(ticker_bars, settings).iloc[1:]
    monkeypatch.setitem(build_marts.indicator_groups, "indicators_trend", (loses_a_row, describe_group))
    with pytest.raises(IndicatorTableNotComplete):
        run(curated, marts_folder)
    assert {path.name: path.read_bytes() for path in marts_folder.iterdir()} == contents_before


def test_a_ticker_that_ends_early_has_missing_days_at_the_end(curated, tmp_path):
    fact_bars = pd.read_parquet(curated / "fact_bars.parquet")
    fact_bars = fact_bars[~((fact_bars["ticker"] == "BBB") & (fact_bars["session_date"] == "2026-12-08"))]
    fact_bars.to_parquet(curated / "fact_bars.parquet", index=False)
    write_manifest(curated, {"fact_bars": len(fact_bars), "dim_date": len(trading_days)})
    run(curated, tmp_path / "marts")
    report = pd.read_parquet(tmp_path / "marts" / "indicator_data_report.parquet").set_index("ticker")
    assert report.loc["BBB", ["missing_days", "longest_gap_in_days"]].tolist() == [3, 3]


@pytest.mark.parametrize("problem", ["no manifest", "wrong row count", "wrong snapshot"])
def test_stops_without_writing_when_curated_is_not_usable(curated, tmp_path, problem):
    if problem == "no manifest":
        (curated / "_curated_manifest.json").unlink()
    elif problem == "wrong row count":
        write_manifest(curated, {"fact_bars": 99, "dim_date": len(trading_days)})
    else:
        write_manifest(curated, {"fact_bars": 9, "dim_date": len(trading_days)}, snapshot_id="20261211")
    with pytest.raises(CuratedLayerNotUsable):
        run(curated, tmp_path / "marts")
    assert not (tmp_path / "marts").exists()
