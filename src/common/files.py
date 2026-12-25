"""
Safe file writing: write to '<name>.tmp' first, then rename to the final name.

If a script stops in the middle of writing, a '.tmp' file is left behind, never a
half-written file that looks valid. The rename (os.replace) also overwrites an
existing file of the same name in one step.

Windows refuses the rename while another program (a viewer, an antivirus) has the
destination file open. replace_file waits and tries again a limited number of times
(settings 'file_writing' in config/settings.yaml), then raises the original error.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from pathlib import Path

from src.common.settings import load_project_settings


def replace_file(temporary_file_path: Path, destination_file_path: Path) -> None:
    """Renames the '.tmp' file to its final name; retries for a short time if Windows refuses."""
    file_writing_settings = load_project_settings()["file_writing"]
    retries_left = file_writing_settings["maximum_retries_of_a_refused_replacement"]
    while True:
        try:
            os.replace(temporary_file_path, destination_file_path)
            return
        except PermissionError:
            if retries_left == 0:
                raise
        retries_left -= 1
        time.sleep(file_writing_settings["seconds_to_wait_between_retries"])


def write_via_temporary_file(
    destination_file_path: Path, write_content_to_path: Callable[[Path], None]
) -> None:
    """Calls write_content_to_path with the '.tmp' path, then renames it to the destination."""
    temporary_file_path = destination_file_path.with_name(destination_file_path.name + ".tmp")
    write_content_to_path(temporary_file_path)
    replace_file(temporary_file_path, destination_file_path)


def write_text_file(text: str, destination_file_path: Path) -> None:
    """Writes UTF-8 text safely."""
    write_via_temporary_file(
        destination_file_path,
        lambda temporary_file_path: temporary_file_path.write_text(text, encoding="utf-8"),
    )


def write_json_file(content: dict, destination_file_path: Path) -> None:
    """Writes a dictionary as indented JSON, safely."""
    write_text_file(json.dumps(content, indent=2, ensure_ascii=False), destination_file_path)
