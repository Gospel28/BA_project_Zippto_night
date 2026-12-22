
"""Reusable functions for file integrity and raw data loading."""

import hashlib
import json
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd


def calculate_checksum(file: BinaryIO) -> str:
    """Calculate the SHA-256 checksum of an open binary file."""

    checksum = hashlib.sha256()

    for chunk in iter(lambda: file.read(65536), b""):
        checksum.update(chunk)

    return checksum.hexdigest()


def load_raw_csv(file_path: str | Path) -> pd.DataFrame:
    """Load a raw CSV file while preserving textual representations."""

    df = pd.read_csv(
        file_path,
        dtype="string",
        keep_default_na=False,
        skip_blank_lines=False
    )

    return df


def load_raw_json(file_path: str | Path) -> Any:
    """Load a UTF-8 encoded JSON file."""

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data
