"""
Every project folder and fixed file location, built with pathlib (OS agnostic).

WHAT THIS MODULE DOES
  - Defines the project root and the folders of every data layer.
  - Builds the raw dataset folder from the source and dataset names.

WHAT THIS MODULE DOES NOT DO
  - Create any folder (each script creates what it writes to).
  - Read settings: names such as 'yfinance' / 'bars_1d' are passed in by the caller.
"""

from __future__ import annotations

from pathlib import Path

# The project root is two folders above this file: src/common/ -> src/ -> project root.
project_root_folder = Path(__file__).resolve().parents[2]

# Configuration files.
config_folder = project_root_folder / "config"
universe_csv_file_path = config_folder / "universe.csv"
settings_file_path = config_folder / "settings.yaml"
quality_rules_file_path = config_folder / "quality_rules.yaml"
known_data_issues_csv_path = config_folder / "known_data_issues.csv"

# Data layers (AGENTS.md section 6).
data_folder = project_root_folder / "data"
raw_data_root_folder = data_folder / "raw"
quarantine_folder = data_folder / "quarantine"
curated_folder = data_folder / "curated"
marts_folder = data_folder / "marts"
logs_folder = data_folder / "meta" / "logs"
profiling_reports_folder = data_folder / "meta" / "profiling"

# Charts for people to open (committed to GitHub).
reports_folder = project_root_folder / "reports"

# Manifest file names, inside data/curated/ and data/marts/.
curated_manifest_file_name = "_curated_manifest.json"
marts_manifest_file_name = "_marts_manifest.json"


def raw_dataset_folder(data_source_name: str, dataset_name: str) -> Path:
    """The folder that holds every snapshot of one dataset, e.g. data/raw/source=yfinance/dataset=bars_1d."""
    return raw_data_root_folder / f"source={data_source_name}" / f"dataset={dataset_name}"


def path_relative_to_project(any_path: Path) -> str:
    """A path shown with forward slashes, relative to the project root (for logs and reports)."""
    return any_path.resolve().relative_to(project_root_folder).as_posix()
