"""
Safe writing of a whole set of output tables: all of them are replaced, or none.

WHAT THIS MODULE DOES
  - write_parquet: writes one table as Parquet, storing the given columns as dates.
  - write_parquet_in_parts: the same for a large table that arrives in parts (one per ticker),
    so the whole table never has to be in memory.
  - write_all_outputs: writes every output as '<name>.tmp' first, then renames them all, and
    writes the manifest last. Used by build_curated.py and build_marts.py.

WHAT THIS MODULE DOES NOT DO
  - Decide what goes into a table or a manifest (each script does that).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.common.files import replace_file, write_json_file


def _to_arrow_table(table_to_write: pd.DataFrame, date_column_names: list[str]) -> pa.Table:
    """The given columns become dates (no time part)."""
    arrow_table = pa.Table.from_pandas(table_to_write, preserve_index=False)
    for date_column_name in date_column_names:
        column_position = arrow_table.schema.get_field_index(date_column_name)
        arrow_table = arrow_table.set_column(
            column_position, date_column_name, arrow_table.column(date_column_name).cast(pa.date32())
        )
    return arrow_table


def write_parquet(table_to_write: pd.DataFrame, date_column_names: list[str], file_path: Path) -> None:
    """Writes a table as Parquet; the given columns are stored as dates (no time part)."""
    pq.write_table(_to_arrow_table(table_to_write, date_column_names), file_path)


def write_parquet_in_parts(
    table_parts: Iterable[pd.DataFrame], date_column_names: list[str], file_path: Path
) -> None:
    """Writes the parts one after the other into one Parquet file. All parts have the same columns."""
    remaining_parts = iter(table_parts)
    first_part = _to_arrow_table(next(remaining_parts), date_column_names)
    with pq.ParquetWriter(file_path, first_part.schema) as parquet_writer:
        parquet_writer.write_table(first_part)
        for table_part in remaining_parts:
            parquet_writer.write_table(_to_arrow_table(table_part, date_column_names))


def write_all_outputs(
    writers_per_final_path: dict[Path, Callable[[Path], None]], manifest: dict, manifest_path: Path
) -> None:
    """
    Phase 1 writes every output to '<name>.tmp'; phase 2 renames them all; the manifest is
    written last, so it only ever describes a fully written set of tables.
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
        replace_file(temporary_path, final_path)
    write_json_file(manifest, manifest_path)
