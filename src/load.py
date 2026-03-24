"""
Load CSV with validation (max size, max rows, encoding).
Edge cases: empty file, invalid encoding → clear errors (no crash).
"""

import pandas as pd
from pathlib import Path

from . import config


def load_csv(path: Path | str) -> pd.DataFrame:
    """
    Load CSV; UTF-8 encoding. Raises on validation failure.
    Edge cases: file too large, too many rows, invalid encoding → clear ValueError/FileNotFoundError.
    Empty or single-row CSV is allowed; profile layer handles them.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > config.MAX_FILE_SIZE_MB:
        raise ValueError(
            f"File too large: {size_mb:.1f} MB (max {config.MAX_FILE_SIZE_MB} MB)"
        )

    try:
        df = pd.read_csv(
            path,
            encoding=config.ENCODING,
            nrows=config.MAX_ROWS + 1,
        )
    except UnicodeDecodeError as e:
        raise ValueError(
            f"File is not valid {config.ENCODING}. Please save the CSV as UTF-8."
        ) from e
    except pd.errors.EmptyDataError:
        return pd.DataFrame()

    if len(df) > 0 and len(df) > config.MAX_ROWS:
        raise ValueError(
            f"Too many rows: {len(df)} (max {config.MAX_ROWS}). Consider sampling or splitting the file."
        )

    return df
