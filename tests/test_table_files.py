"""Tests of src/common/table_files.py: all outputs are replaced, or none."""

from __future__ import annotations

import pytest

from src.common.table_files import write_all_outputs


def test_a_failure_leaves_the_previous_files_untouched(tmp_path):
    first_path, second_path, manifest_path = tmp_path / "a.txt", tmp_path / "b.txt", tmp_path / "manifest.json"
    first_path.write_text("old", encoding="utf-8")

    def failing_writer(path):
        raise RuntimeError("disk problem")

    with pytest.raises(RuntimeError):
        write_all_outputs(
            {first_path: lambda path: path.write_text("new", encoding="utf-8"), second_path: failing_writer},
            {"run": 2}, manifest_path,
        )
    assert first_path.read_text(encoding="utf-8") == "old"
    assert [path.name for path in tmp_path.iterdir()] == ["a.txt"]
