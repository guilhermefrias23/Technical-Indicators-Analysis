"""
Reads config/universe.csv, the only place that defines the project's scope (decision 10).

WHAT THIS MODULE DOES
  - load_universe_table: every row of the file, cleaned (used for dim_instrument).
  - select_active_tickers: the symbols marked active = TRUE (used by ingest and check R05).

WHAT THIS MODULE DOES NOT DO
  - Change universe.csv. The owner edits it by hand.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_universe_table(universe_csv_path: Path) -> pd.DataFrame:
    """
    Reads universe.csv and returns every ticker row, all values as text.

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
    return universe_table[universe_table["symbol"] != ""]


def select_active_tickers(universe_table: pd.DataFrame) -> list[str]:
    """
    Returns the symbols whose 'active' column is TRUE (accepts TRUE, True or true).
    Stops with an error if an active ticker appears twice, so the owner fixes the CSV.
    """
    rows_marked_as_active = universe_table["active"].str.upper() == "TRUE"
    active_tickers = universe_table.loc[rows_marked_as_active, "symbol"].tolist()

    duplicated_tickers = sorted({ticker for ticker in active_tickers if active_tickers.count(ticker) > 1})
    if duplicated_tickers:
        raise ValueError(f"universe.csv has duplicated tickers, please fix: {duplicated_tickers}")

    return active_tickers
