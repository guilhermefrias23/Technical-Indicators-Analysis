"""
The data-quality checks of config/quality_rules.yaml, implemented as functions
(decisions 17 to 20). Used by the transform step (src/transform/build_curated.py).

WHAT THIS MODULE DOES
  - Loads quality_rules.yaml and verifies that the check ids declared there are exactly the
    check ids implemented here (so the YAML and the code can never drift apart).
  - File-level checks F02 to F04: raise FileLevelCheckFailure (the run must stop).
    (F01, "snapshot is COMPLETE", is enforced by src/common/snapshots.py.)
  - Row-level checks R01 to R15, R17, R18 and the within-ticker check D01: return, for every
    check id, which rows FAIL it. A row failing at least one check goes to quarantine.

HOW THE ROW CHECKS TREAT MISSING OR WRONG-TYPE VALUES
  - A missing or null value fails R01 only. A value of the wrong JSON type fails R02 to R04 only.
  - Every other check is evaluated only on values that are present and of the right type,
    so one bad value is reported once, under the check that describes it.

WHAT THIS MODULE DOES NOT DO
  - Decide anything: rules, columns and texts come from quality_rules.yaml.
  - Read or write curated / quarantine files.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import yaml

from src.common.snapshots import read_raw_records_as_stored

# Every check id implemented in this module (R16 was dropped by the owner, decision 20).
implemented_check_ids = frozenset(
    {"F01", "F02", "F03", "F04"}
    | {f"R{check_number:02d}" for check_number in range(1, 16)}
    | {"R17", "R18", "D01"}
)

session_date_pattern = r"\d{4}-\d{2}-\d{2}"
session_date_format = "%Y-%m-%d"
fetched_at_utc_pattern = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"
fetched_at_utc_format = "%Y-%m-%dT%H:%M:%SZ"


class FileLevelCheckFailure(Exception):
    """A whole ticker file cannot be trusted; the transform run must stop (decision 20)."""

    def __init__(self, check_id: str, ticker_symbol: str, details: str) -> None:
        super().__init__(f"{check_id} failed for {ticker_symbol}: {details}")
        self.check_id = check_id
        self.ticker_symbol = ticker_symbol


# =============================================================================
# THE RULES FILE
# =============================================================================

def load_quality_rules(quality_rules_path: Path) -> dict:
    """Reads config/quality_rules.yaml."""
    with quality_rules_path.open(encoding="utf-8") as quality_rules_file:
        return yaml.safe_load(quality_rules_file)


def all_declared_checks(quality_rules: dict) -> list[dict]:
    """Every check entry of the rules file, file-level first."""
    return (
        quality_rules["file_level_checks"]["checks"]
        + quality_rules["row_level_checks"]
        + quality_rules["within_ticker_checks"]
    )


def verify_rules_match_implemented_checks(quality_rules: dict) -> None:
    """Stops with an error if the YAML declares a check the code lacks, or the other way round."""
    declared_check_ids = {check["id"] for check in all_declared_checks(quality_rules)}
    if declared_check_ids != implemented_check_ids:
        raise ValueError(
            "quality_rules.yaml and the code disagree. "
            f"Only in the YAML: {sorted(declared_check_ids - implemented_check_ids)}. "
            f"Only in the code: {sorted(implemented_check_ids - declared_check_ids)}."
        )


def readable_reason_per_check(quality_rules: dict) -> dict[str, str]:
    """For each check id, a readable reason such as 'R09 prices_strictly_positive: value > 0'."""
    return {
        check["id"]: f"{check['id']} {check['name']}: {check['rule']}"
        for check in all_declared_checks(quality_rules)
    }


def required_columns(quality_rules: dict) -> list[str]:
    """The required raw columns, in the order of expected_schema."""
    return [
        column_name
        for column_name, column_spec in quality_rules["expected_schema"]["columns"].items()
        if column_spec.get("required")
    ]


def columns_of_row_check(quality_rules: dict, check_id: str) -> list[str]:
    """The 'columns' list of one row-level check in the YAML."""
    for check in quality_rules["row_level_checks"]:
        if check["id"] == check_id:
            return check["columns"]
    raise KeyError(f"Row check {check_id} not found in quality_rules.yaml")


# =============================================================================
# FILE-LEVEL CHECKS (F02 to F04): a failure stops the run
# =============================================================================

def read_ticker_file_or_fail_f02(raw_file_path: Path, ticker_symbol: str) -> list[dict]:
    """F02: the file opens and every line parses as a JSON object."""
    try:
        raw_records = read_raw_records_as_stored(raw_file_path)
    except (OSError, EOFError, ValueError) as read_error:  # missing, not gzip, bad JSON, bad text
        raise FileLevelCheckFailure(
            "F02", ticker_symbol, f"{type(read_error).__name__}: {read_error}"
        ) from read_error
    for line_number, raw_record in enumerate(raw_records, start=1):
        if not isinstance(raw_record, dict):
            raise FileLevelCheckFailure("F02", ticker_symbol, f"line {line_number} is not a JSON object")
    return raw_records


def check_row_count_or_fail_f03(raw_records: list[dict], rows_in_manifest: int, ticker_symbol: str) -> None:
    """F03: the number of rows equals the manifest's rows_saved."""
    if len(raw_records) != rows_in_manifest:
        raise FileLevelCheckFailure(
            "F03", ticker_symbol, f"{len(raw_records)} rows in the file, {rows_in_manifest} in the manifest"
        )


def check_required_columns_or_fail_f04(
    raw_records: list[dict], columns_that_must_exist: list[str], ticker_symbol: str
) -> None:
    """F04: every required column exists in the file (in at least one row)."""
    columns_in_file = set().union(*(raw_record.keys() for raw_record in raw_records))
    missing_columns = [column for column in columns_that_must_exist if column not in columns_in_file]
    if missing_columns:
        raise FileLevelCheckFailure("F04", ticker_symbol, f"missing columns {missing_columns}")


# =============================================================================
# ROW-LEVEL AND WITHIN-TICKER CHECKS: a failure sends the row to quarantine
# =============================================================================

def raw_values_of_column(raw_records: list[dict], column_name: str) -> pd.Series:
    """One column exactly as stored (Python objects, no conversion); a missing key gives None."""
    return pd.Series([raw_record.get(column_name) for raw_record in raw_records], dtype=object)


def describe_value_kinds(raw_values: pd.Series) -> dict[str, pd.Series]:
    """Which values are null, JSON numbers, JSON integers, or JSON text (true/false is none of them)."""
    value_types = raw_values.map(type)
    is_null = raw_values.isna()
    return {
        "is_null": is_null,
        "is_number": ~is_null & value_types.isin([int, float]),
        "is_integer": ~is_null & (value_types == int),
        "is_text": ~is_null & (value_types == str),
    }


def find_failing_rows_per_check(
    raw_records: list[dict],
    ticker_from_file_name: str,
    active_tickers: set[str],
    expected_source_name: str,
    trading_days_text: set[str],
    quality_rules: dict,
) -> dict[str, pd.Series]:
    """
    Runs R01 to R15, R17, R18 and D01 on the rows of ONE ticker file.
    Returns {check id: boolean Series, True where the row FAILS that check}.
    """
    column_names = required_columns(quality_rules)
    raw_columns = {column: raw_values_of_column(raw_records, column) for column in column_names}
    value_kinds = {column: describe_value_kinds(raw_columns[column]) for column in column_names}
    no_failure = pd.Series(False, index=range(len(raw_records)))

    def any_column_fails(columns: list[str], failure_for_column) -> pd.Series:
        failing_rows = no_failure.copy()
        for column in columns:
            failing_rows |= failure_for_column(column)
        return failing_rows

    def numbers_of(column: str) -> pd.Series:
        """Numeric values; NaN where the value is missing or not a number (comparisons give False)."""
        return raw_columns[column].where(value_kinds[column]["is_number"]).astype("float64")

    def texts_of(column: str) -> pd.Series:
        """Text values; '' where the value is missing or not text."""
        return raw_columns[column].where(value_kinds[column]["is_text"], "").astype(str)

    failing_rows_per_check: dict[str, pd.Series] = {}

    # --- Completeness and data types ------------------------------------------------
    failing_rows_per_check["R01"] = any_column_fails(
        columns_of_row_check(quality_rules, "R01"), lambda c: value_kinds[c]["is_null"]
    )
    failing_rows_per_check["R02"] = any_column_fails(
        columns_of_row_check(quality_rules, "R02"),
        lambda c: ~value_kinds[c]["is_null"] & ~value_kinds[c]["is_number"],
    )
    failing_rows_per_check["R03"] = any_column_fails(
        columns_of_row_check(quality_rules, "R03"),
        lambda c: ~value_kinds[c]["is_null"] & ~value_kinds[c]["is_integer"],
    )
    failing_rows_per_check["R04"] = any_column_fails(
        columns_of_row_check(quality_rules, "R04"),
        lambda c: ~value_kinds[c]["is_null"] & ~value_kinds[c]["is_text"],
    )

    # --- Format and length of text values -------------------------------------------
    ticker_texts = texts_of("ticker")
    failing_rows_per_check["R05"] = value_kinds["ticker"]["is_text"] & (
        (ticker_texts != ticker_from_file_name) | ~ticker_texts.isin(active_tickers)
    )

    session_date_texts = texts_of("session_date")
    session_dates = pd.to_datetime(
        session_date_texts.where(session_date_texts.str.fullmatch(session_date_pattern)),
        format=session_date_format,
        errors="coerce",
    )
    session_date_is_valid = session_dates.notna()
    failing_rows_per_check["R06"] = value_kinds["session_date"]["is_text"] & ~session_date_is_valid

    failing_rows_per_check["R07"] = value_kinds["source"]["is_text"] & (
        texts_of("source") != expected_source_name
    )

    fetched_at_utc_texts = texts_of("fetched_at_utc")
    fetched_at_utc_is_valid = pd.to_datetime(
        fetched_at_utc_texts.where(fetched_at_utc_texts.str.fullmatch(fetched_at_utc_pattern)),
        format=fetched_at_utc_format,
        errors="coerce",
    ).notna()
    failing_rows_per_check["R08"] = value_kinds["fetched_at_utc"]["is_text"] & ~fetched_at_utc_is_valid

    # --- Value ranges (NaN never fails a comparison, so wrong types are not re-reported)
    failing_rows_per_check["R09"] = any_column_fails(
        columns_of_row_check(quality_rules, "R09"), lambda c: numbers_of(c) <= 0
    )
    failing_rows_per_check["R10"] = any_column_fails(
        columns_of_row_check(quality_rules, "R10"),
        lambda c: value_kinds[c]["is_integer"] & (numbers_of(c) < 0),
    )
    failing_rows_per_check["R11"] = any_column_fails(
        columns_of_row_check(quality_rules, "R11"), lambda c: numbers_of(c) < 0
    )
    failing_rows_per_check["R12"] = any_column_fails(
        columns_of_row_check(quality_rules, "R12"), lambda c: numbers_of(c) < 0
    )

    # --- OHLC consistency -----------------------------------------------------------
    open_prices, high_prices = numbers_of("open"), numbers_of("high")
    low_prices, close_prices = numbers_of("low"), numbers_of("close")
    failing_rows_per_check["R13"] = high_prices < low_prices
    failing_rows_per_check["R14"] = (open_prices < low_prices) | (open_prices > high_prices)
    failing_rows_per_check["R15"] = (close_prices < low_prices) | (close_prices > high_prices)

    # --- Dates ------------------------------------------------------------------------
    failing_rows_per_check["R17"] = session_date_is_valid & ~session_date_texts.isin(trading_days_text)
    failing_rows_per_check["R18"] = (
        session_date_is_valid
        & fetched_at_utc_is_valid
        & (session_date_texts > fetched_at_utc_texts.str[:10])  # YYYY-MM-DD text order = date order
    )

    # --- Within the ticker: duplicated dates, EVERY copy fails ------------------------
    session_date_is_text = value_kinds["session_date"]["is_text"]
    failing_rows_per_check["D01"] = (
        session_date_texts[session_date_is_text]
        .duplicated(keep=False)
        .reindex(no_failure.index, fill_value=False)
    )

    return {check_id: failing_rows.astype(bool) for check_id, failing_rows in failing_rows_per_check.items()}
