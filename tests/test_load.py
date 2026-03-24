"""Tests for load module (M2: validation, encoding, limits)."""

import pytest
import tempfile
from pathlib import Path

from src.load import load_csv
from src import config

ROOT = Path(__file__).resolve().parent.parent


def test_load_csv_missing_file():
    with pytest.raises(FileNotFoundError):
        load_csv(ROOT / "nonexistent.csv")


def test_load_csv_valid_utf8():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("a,b\n1,2\n3,4\n")
        path = Path(f.name)
    try:
        df = load_csv(path)
        assert len(df) == 2
        assert list(df.columns) == ["a", "b"]
    finally:
        path.unlink(missing_ok=True)


def test_load_csv_invalid_encoding():
    with tempfile.NamedTemporaryFile(mode="wb", suffix=".csv", delete=False) as f:
        f.write(b"\xff\xfe\x00\x01")  # non-UTF-8
        path = Path(f.name)
    try:
        with pytest.raises(ValueError, match="UTF-8"):
            load_csv(path)
    finally:
        path.unlink(missing_ok=True)


def test_load_csv_empty_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("")
        path = Path(f.name)
    try:
        df = load_csv(path)
        assert df is not None
        assert len(df) == 0
    finally:
        path.unlink(missing_ok=True)


def test_load_csv_single_row():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("x,y\n1,2\n")
        path = Path(f.name)
    try:
        df = load_csv(path)
        assert len(df) == 1
    finally:
        path.unlink(missing_ok=True)
