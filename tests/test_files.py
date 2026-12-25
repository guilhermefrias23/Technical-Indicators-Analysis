"""Tests of src/common/files.py: a refused replacement is tried again, but not forever."""

from __future__ import annotations

import os

import pytest

from src.common import files
from src.common.settings import load_project_settings
from src.common.table_files import write_all_outputs

file_writing_settings = load_project_settings()["file_writing"]


@pytest.fixture
def refuse_replacements(monkeypatch):
    """Makes the first N replacements fail as Windows does; returns the attempts and the waits."""
    real_replace = os.replace
    attempts, waits = [], []

    def start_refusing(number_of_refusals):
        def replace(source_path, destination_path):
            attempts.append(destination_path)
            if len(attempts) <= number_of_refusals:
                raise PermissionError(13, "Access is denied")
            real_replace(source_path, destination_path)

        monkeypatch.setattr(files.os, "replace", replace)
        monkeypatch.setattr(files.time, "sleep", waits.append)
        return attempts, waits

    return start_refusing


def test_a_short_refusal_is_survived(tmp_path, refuse_replacements):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text("old", encoding="utf-8")
    attempts, waits = refuse_replacements(3)
    files.write_text_file("new", manifest_path)
    assert manifest_path.read_text(encoding="utf-8") == "new"
    assert len(attempts) == 4
    assert waits == [file_writing_settings["seconds_to_wait_between_retries"]] * 3
    assert [path.name for path in tmp_path.iterdir()] == ["manifest.json"]


def test_a_lasting_refusal_stops_with_the_original_error(tmp_path, refuse_replacements):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text("old", encoding="utf-8")
    attempts, _ = refuse_replacements(1000)
    with pytest.raises(PermissionError, match="Access is denied"):
        files.write_text_file("new", manifest_path)
    assert len(attempts) == 1 + file_writing_settings["maximum_retries_of_a_refused_replacement"]
    assert manifest_path.read_text(encoding="utf-8") == "old"


def test_other_errors_are_not_retried(tmp_path, refuse_replacements):
    attempts, waits = refuse_replacements(0)
    with pytest.raises(FileNotFoundError):
        files.replace_file(tmp_path / "missing.tmp", tmp_path / "manifest.json")
    assert len(attempts) == 1 and waits == []


def test_tables_use_the_same_retry(tmp_path, refuse_replacements):
    table_path, manifest_path = tmp_path / "a.txt", tmp_path / "manifest.json"
    attempts, _ = refuse_replacements(2)
    write_all_outputs({table_path: lambda path: path.write_text("new", encoding="utf-8")}, {"run": 2}, manifest_path)
    assert table_path.read_text(encoding="utf-8") == "new"
    assert attempts == [table_path] * 3 + [manifest_path]
