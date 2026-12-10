"""
Raw snapshot helpers: which snapshot is usable, and how a raw ticker file is read.

WHAT THIS MODULE DOES
  - find_latest_complete_snapshot_folder: the snapshot rule of the project. Only the most
    recent snapshot whose _manifest.json status is COMPLETE may be used (AGENTS.md section 7).
  - read_raw_records_as_stored: reads one <TICKER>.ndjson.gz file without any type conversion.

WHAT THIS MODULE DOES NOT DO
  - Write or delete snapshots (that belongs to the ingest script).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path


def find_latest_complete_snapshot_folder(dataset_folder: Path) -> tuple[Path, dict]:
    """
    Returns the most recent 'snapshot_id=...' folder whose manifest says COMPLETE,
    together with the manifest content. Folders without a manifest, or with status
    IN_PROGRESS / INCOMPLETE, are ignored.
    """
    # snapshot_id is YYYYMMDD, so sorting the folder names also sorts them by date.
    snapshot_folders_newest_first = sorted(
        (folder for folder in dataset_folder.glob("snapshot_id=*") if folder.is_dir()),
        key=lambda folder: folder.name,
        reverse=True,
    )
    for snapshot_folder in snapshot_folders_newest_first:
        manifest_file_path = snapshot_folder / "_manifest.json"
        if not manifest_file_path.is_file():
            continue
        manifest_content = json.loads(manifest_file_path.read_text(encoding="utf-8"))
        if manifest_content.get("status") == "COMPLETE":
            return snapshot_folder, manifest_content
    raise FileNotFoundError(f"No COMPLETE snapshot found in {dataset_folder}")


def read_raw_records_as_stored(raw_file_path: Path) -> list[dict]:
    """Parses every NDJSON line of a raw ticker file into a Python dict, with no type conversion."""
    raw_records_as_stored = []
    with gzip.open(raw_file_path, "rt", encoding="utf-8") as raw_file:
        for line_text in raw_file:
            if line_text.strip():
                raw_records_as_stored.append(json.loads(line_text))
    return raw_records_as_stored
