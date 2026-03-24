"""Tests for profile module (M2: schema detection, stats, anomaly hints)."""

import pytest
import pandas as pd

from src.profile import profile_schema, profile_stats
from src import config


def test_profile_schema_empty_df():
    df = pd.DataFrame()
    schema = profile_schema(df)
    assert schema["rows"] == 0
    assert schema["columns"] == []
    assert "column_types" in schema


def test_profile_schema_numeric_and_category():
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "x"]})
    schema = profile_schema(df)
    assert schema["rows"] == 3
    assert schema["columns"] == ["a", "b"]
    assert schema["column_types"]["a"] == config.COLUMN_TYPE_NUMERIC
    assert schema["column_types"]["b"] == config.COLUMN_TYPE_CATEGORY
    assert len(schema["column_meta"]) == 2


def test_profile_schema_date_detection():
    df = pd.DataFrame({"dt": ["2020-01-01", "2020-01-02", "2020-01-03"]})
    schema = profile_schema(df)
    assert schema["column_types"]["dt"] == config.COLUMN_TYPE_DATE


def test_profile_schema_all_null_column():
    df = pd.DataFrame({"a": [1, 2], "b": [None, None]})
    schema = profile_schema(df)
    assert schema["column_meta"][1]["n_null"] == 2
    stats = profile_stats(df, schema)
    assert any("no non-null" in h for h in stats["anomaly_hints"])


def test_profile_stats_single_row():
    df = pd.DataFrame({"a": [1], "b": [2.0]})
    schema = profile_schema(df)
    stats = profile_stats(df, schema)
    assert "Single row" in stats["anomaly_hints"][0]
    assert "a" in stats["numeric"]
    assert "b" in stats["numeric"]


def test_profile_stats_anomaly_high_nulls():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [1, None, None, None, None]})
    schema = profile_schema(df)
    stats = profile_stats(df, schema)
    assert any("missing" in h for h in stats["anomaly_hints"])


def test_profile_stats_constant_column():
    df = pd.DataFrame({"a": [1, 1, 1], "b": [2, 3, 4]})
    schema = profile_schema(df)
    stats = profile_stats(df, schema)
    assert any("constant" in h.lower() or "variation" in h.lower() for h in stats["anomaly_hints"])
