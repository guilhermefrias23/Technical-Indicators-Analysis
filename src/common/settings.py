"""
Reads config/settings.yaml (the project settings) once and returns it as a dictionary.

WHAT THIS MODULE DOES NOT DO
  - Provide default values: a missing setting raises an error where it is used,
    so a typo in settings.yaml is never silently replaced by a hidden default.
"""

from __future__ import annotations

from functools import cache

import yaml

from src.common.paths import settings_file_path


@cache
def load_project_settings() -> dict:
    """Returns the content of config/settings.yaml (read from disk only the first time)."""
    with settings_file_path.open(encoding="utf-8") as settings_file:
        return yaml.safe_load(settings_file)
