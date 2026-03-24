"""Tests for AI summary layer (M4)."""

import json
from unittest.mock import patch, MagicMock

from src import config
from src.ai_summary import generate_summary, _compact_context, _normalize_parsed


def _sample_profile():
    return {
        "schema": {
            "rows": 10,
            "columns": ["a", "b"],
            "column_meta": [
                {"name": "a", "detected_type": config.COLUMN_TYPE_NUMERIC, "n_null": 0, "n_unique": 10},
                {"name": "b", "detected_type": config.COLUMN_TYPE_CATEGORY, "n_null": 0, "n_unique": 2},
            ],
            "column_types": {"a": config.COLUMN_TYPE_NUMERIC, "b": config.COLUMN_TYPE_CATEGORY},
        },
        "stats": {
            "numeric": {"a": {"count": 10, "mean": 5.0, "min": 1, "max": 9}},
            "categorical": {"b": {"count": 10, "n_unique": 2, "top": "x", "freq": 6}},
            "date": {},
            "anomaly_hints": ["Test hint"],
        },
    }


def test_compact_context_structure():
    ctx = _compact_context(_sample_profile(), ["Chart A"])
    assert ctx["dataset"]["rows"] == 10
    assert "numeric_summary" in ctx
    assert ctx["chart_titles"] == ["Chart A"]
    assert "anomaly_hints" in ctx


def test_normalize_parsed():
    out = _normalize_parsed({"summary": "S", "trends": "T", "anomalies": "A", "caveats": "C"})
    assert out == {"summary": "S", "trends": "T", "anomalies": "A", "caveats": "C"}


def test_generate_summary_no_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with patch("src.config.ensure_env_loaded", lambda: None):
        out = generate_summary(_sample_profile(), ["T1"])
    assert "OPENAI_API_KEY" in out["summary"] or "disabled" in out["summary"].lower()
    assert "caveats" in out


def test_generate_summary_with_mock_openai(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    fake_payload = {
        "summary": "Overall stable.",
        "trends": "Upward in Q1.",
        "anomalies": "None notable.",
        "caveats": "Limited sample.",
    }

    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps(fake_payload)))]

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_resp

    with patch("src.config.ensure_env_loaded", lambda: None):
        with patch("src.ai_summary.OpenAI", return_value=mock_client):
            out = generate_summary(_sample_profile(), ["Sales trend"])

    assert out["summary"] == "Overall stable."
    assert out["trends"] == "Upward in Q1."
    mock_client.chat.completions.create.assert_called_once()
    call_kw = mock_client.chat.completions.create.call_args.kwargs
    assert call_kw["max_tokens"] == config.AI_SUMMARY_MAX_OUTPUT_TOKENS
    assert call_kw["response_format"] == {"type": "json_object"}
