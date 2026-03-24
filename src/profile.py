"""
Schema detection and profiling: column types, summary stats, anomaly hints.
Handles edge cases: empty column, all-null, single row (no crash).
"""

import pandas as pd
import numpy as np
from . import config


# Name patterns that suggest ID columns (exclude from most charts)
ID_COLUMN_PATTERNS = ("_id", "id", "Id", "ID")


def _detect_column_type(series: pd.Series, name: str) -> str:
    """Detect semantic type: date, category, numeric, or id."""
    # Already datetime
    if pd.api.types.is_datetime64_any_dtype(series):
        return config.COLUMN_TYPE_DATE

    # Numeric
    if pd.api.types.is_numeric_dtype(series):
        # High cardinality + name suggests ID → id
        if series.nunique() > max(100, len(series) * 0.5):
            name_lower = name.lower()
            if any(p in name_lower for p in ID_COLUMN_PATTERNS):
                return config.COLUMN_TYPE_ID
        return config.COLUMN_TYPE_NUMERIC

    # Try parsing as date (object column): by name hint or by content
    if series.dtype == object or series.dtype.name == "string":
        name_lower = name.lower()
        try:
            parsed = pd.to_datetime(series.dropna(), errors="coerce", format="mixed")
            if len(parsed) > 0 and parsed.notna().sum() >= max(1, len(series) * 0.5):
                return config.COLUMN_TYPE_DATE
        except Exception:
            pass
        # Object with few unique → category; else id if name suggests it
        n_unique = series.nunique()
        if n_unique <= max(50, len(series) * 0.3):
            return config.COLUMN_TYPE_CATEGORY
        if any(p in name_lower for p in ID_COLUMN_PATTERNS):
            return config.COLUMN_TYPE_ID
        return config.COLUMN_TYPE_CATEGORY

    return config.COLUMN_TYPE_CATEGORY


def _safe_stat(val) -> float | str | None:
    """Convert stat for JSON (NaN → None)."""
    if pd.isna(val):
        return None
    if isinstance(val, (np.floating, np.integer)):
        return float(val) if np.isfinite(val) else None
    return str(val)


def profile_schema(df: pd.DataFrame) -> dict:
    """
    Return schema: columns with detected types, null counts, unique counts.
    Empty DataFrame → returns empty columns list. All-null columns still listed with type.
    """
    if df is None or (isinstance(df, pd.DataFrame) and df.empty and df.shape[1] == 0):
        return {"rows": 0, "columns": [], "column_types": {}}

    rows = len(df)
    columns = list(df.columns)
    column_meta = []
    column_types = {}

    for col in columns:
        s = df[col]
        n_null = int(s.isna().sum())
        n_unique = int(s.nunique()) if len(s) > 0 else 0
        detected = _detect_column_type(s, col)
        column_types[col] = detected
        column_meta.append(
            {
                "name": col,
                "dtype": str(s.dtype),
                "detected_type": detected,
                "n_null": n_null,
                "n_unique": n_unique,
            }
        )

    return {
        "rows": rows,
        "columns": columns,
        "column_meta": column_meta,
        "column_types": column_types,
    }


def profile_stats(df: pd.DataFrame, schema: dict | None = None) -> dict:
    """
    Return summary statistics and anomaly_hints.
    Uses schema if provided for type-aware stats; otherwise infers from df.
    Edge cases: empty column → skip in describe, add hint. Single row → add hint.
    """
    if df is None or (isinstance(df, pd.DataFrame) and len(df) == 0):
        return {
            "numeric": {},
            "categorical": {},
            "date": {},
            "anomaly_hints": ["Dataset is empty — no statistics to compute."],
        }

    if schema is None:
        schema = profile_schema(df)

    rows = schema.get("rows", len(df))
    column_types = schema.get("column_types", {})

    numeric_stats = {}
    categorical_stats = {}
    date_stats = {}
    anomaly_hints = []

    # Single row
    if rows == 1:
        anomaly_hints.append("Single row — time series and distribution charts may be limited or skipped.")

    for col in df.columns:
        s = df[col].dropna()
        detected = column_types.get(col, config.COLUMN_TYPE_CATEGORY)

        # All-null or empty column
        if len(s) == 0:
            anomaly_hints.append(f"Column '{col}' has no non-null values — excluded from charts.")
            continue

        if detected == config.COLUMN_TYPE_NUMERIC:
            desc = df[col].describe()
            numeric_stats[col] = {
                k: _safe_stat(desc[k])
                for k in ("count", "mean", "std", "min", "25%", "50%", "75%", "max")
                if k in desc.index
            }
            # Simple outlier hint: values beyond 1.5*IQR
            q1, q3 = df[col].quantile(0.25), df[col].quantile(0.75)
            if q1 != q3:
                iqr = q3 - q1
                low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                n_out = ((df[col] < low) | (df[col] > high)).sum()
                if n_out > 0:
                    anomaly_hints.append(
                        f"Column '{col}': {int(n_out)} value(s) outside 1.5×IQR (possible outliers)."
                    )
            # Zero variance
            if df[col].std() == 0 or (df[col].std() != df[col].std()):  # nan std
                anomaly_hints.append(f"Column '{col}' has no variation (constant).")

        elif detected == config.COLUMN_TYPE_CATEGORY:
            vc = df[col].value_counts()
            top = vc.index[0] if len(vc) > 0 else None
            categorical_stats[col] = {
                "count": int(df[col].notna().sum()),
                "n_unique": int(df[col].nunique()),
                "top": str(top) if top is not None else None,
                "freq": int(vc.iloc[0]) if len(vc) > 0 else None,
            }

        elif detected == config.COLUMN_TYPE_DATE:
            pd_col = pd.to_datetime(df[col], errors="coerce", format="mixed")
            valid = pd_col.notna()
            if valid.any():
                date_stats[col] = {
                    "min": str(pd_col.min()),
                    "max": str(pd_col.max()),
                    "count": int(valid.sum()),
                }

    # High null share
    for col in df.columns:
        n_null = df[col].isna().sum()
        if rows > 0 and n_null / rows > 0.5:
            anomaly_hints.append(
                f"Column '{col}': {n_null}/{rows} ({100*n_null/rows:.0f}%) missing values."
            )

    return {
        "numeric": numeric_stats,
        "categorical": categorical_stats,
        "date": date_stats,
        "anomaly_hints": anomaly_hints,
    }
