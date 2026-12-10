"""
Safe file writing: write to '<name>.tmp' first, then rename to the final name.

If a script stops in the middle of writing, a '.tmp' file is left behind, never a
half-written file that looks valid. The rename (os.replace) also overwrites an
existing file of the same name in one step.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path


def write_via_temporary_file(
    destination_file_path: Path, write_content_to_path: Callable[[Path], None]
) -> None:
    """Calls write_content_to_path with the '.tmp' path, then renames it to the destination."""
    temporary_file_path = destination_file_path.with_name(destination_file_path.name + ".tmp")
    write_content_to_path(temporary_file_path)
    os.replace(temporary_file_path, destination_file_path)


def write_text_file(text: str, destination_file_path: Path) -> None:
    """Writes UTF-8 text safely."""
    write_via_temporary_file(
        destination_file_path,
        lambda temporary_file_path: temporary_file_path.write_text(text, encoding="utf-8"),
    )


def write_json_file(content: dict, destination_file_path: Path) -> None:
    """Writes a dictionary as indented JSON, safely."""
    write_text_file(json.dumps(content, indent=2, ensure_ascii=False), destination_file_path)
