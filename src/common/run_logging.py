"""
Run logging and UTC time helpers shared by every pipeline step.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path


def create_run_logger(logger_name: str, run_log_file_path: Path) -> logging.Logger:
    """Creates a logger that writes to the console and to the run log file at the same time."""
    run_logger = logging.getLogger(logger_name)
    run_logger.setLevel(logging.INFO)
    run_logger.handlers.clear()

    message_format = logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s")

    console_output = logging.StreamHandler()
    console_output.setFormatter(message_format)
    run_logger.addHandler(console_output)

    log_file_output = logging.FileHandler(run_log_file_path, encoding="utf-8")
    log_file_output.setFormatter(message_format)
    run_logger.addHandler(log_file_output)

    return run_logger


def current_utc_time_as_text() -> str:
    """Current time in UTC, as text like 2026-11-28T19:30:05Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
