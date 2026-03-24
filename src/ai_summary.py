"""
AI summary layer: OpenAI chat completion with structured JSON output.
Uses aggregated metrics + chart titles + anomaly hints only (no raw rows).
"""

from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI

from . import config

# Default model (override with OPENAI_MODEL in .env / container env)
OPENAI_MODEL_DEFAULT = "gpt-4o-mini"

# Do not send long strings (PII / free-text risk)
_MAX_TOP_LABEL_LEN = 40
_MAX_ANOMALY_HINTS = 25
_MAX_NUMERIC_COLS = 12


def _truncate(s: str, max_len: int) -> str:
    s = str(s).strip()
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def _compact_context(profile: dict, chart_descriptions: list[str]) -> dict:
    """
    Build a JSON-serializable context for the model: aggregates only.
    """
    schema = profile.get("schema") or {}
    stats = profile.get("stats") or {}

    column_meta = schema.get("column_meta") or []
    columns_compact = [
        {
            "name": m.get("name"),
            "type": m.get("detected_type"),
            "n_null": m.get("n_null"),
            "n_unique": m.get("n_unique"),
        }
        for m in column_meta[:50]
    ]

    numeric = stats.get("numeric") or {}
    numeric_compact: dict[str, Any] = {}
    for i, (col, vals) in enumerate(numeric.items()):
        if i >= _MAX_NUMERIC_COLS:
            break
        numeric_compact[col] = {k: vals.get(k) for k in ("count", "mean", "std", "min", "max")}

    categorical = stats.get("categorical") or {}
    categorical_compact: dict[str, Any] = {}
    for col, vals in list(categorical.items())[:20]:
        top = vals.get("top")
        top_s = _truncate(top, _MAX_TOP_LABEL_LEN) if top is not None else None
        categorical_compact[col] = {
            "count": vals.get("count"),
            "n_unique": vals.get("n_unique"),
            "top_label": top_s,
            "top_freq": vals.get("freq"),
        }

    date_stats = stats.get("date") or {}
    date_compact = {k: {kk: v.get(kk) for kk in ("min", "max", "count")} for k, v in list(date_stats.items())[:10]}

    hints = stats.get("anomaly_hints") or []
    hints = [_truncate(h, 200) for h in hints[:_MAX_ANOMALY_HINTS]]

    charts = [_truncate(t, 120) for t in (chart_descriptions or [])[:10]]

    return {
        "dataset": {
            "rows": schema.get("rows"),
            "n_columns": len(schema.get("columns") or []),
            "columns": columns_compact,
        },
        "numeric_summary": numeric_compact,
        "categorical_summary": categorical_compact,
        "date_summary": date_compact,
        "anomaly_hints": hints,
        "chart_titles": charts,
    }


def _empty_summary(caveats: str) -> dict[str, str]:
    out = {k: "" for k in config.AI_SUMMARY_KEYS}
    out["caveats"] = caveats
    return out


def _normalize_parsed(obj: Any) -> dict[str, str]:
    """Ensure all AI_SUMMARY_KEYS exist and are strings."""
    if not isinstance(obj, dict):
        return _empty_summary("AI returned invalid JSON structure.")
    result: dict[str, str] = {}
    for key in config.AI_SUMMARY_KEYS:
        val = obj.get(key, "")
        result[key] = _truncate(str(val), 4000) if val is not None else ""
    return result


def generate_summary(profile: dict, chart_descriptions: list[str]) -> dict[str, str]:
    """
    Return structured insight dict with keys: summary, trends, anomalies, caveats.
    Uses OpenAI when OPENAI_API_KEY is set; otherwise returns a clear fallback.
    """
    config.ensure_env_loaded()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return {
            "summary": "AI executive summary is disabled: no OPENAI_API_KEY found. Set it in the environment or in a project-root .env file.",
            "trends": "",
            "anomalies": "",
            "caveats": "Configure OPENAI_API_KEY (Docker/systemd env or .env) to generate an AI summary. The report still includes charts and profiling metrics.",
        }

    context = _compact_context(profile, chart_descriptions)
    context_json = json.dumps(context, ensure_ascii=False, default=str)

    system = (
        "You are a business data analyst. You receive ONLY aggregated statistics and chart titles "
        "(no raw rows). Write concise insights in English. "
        "Do not invent numbers or categories not present in the JSON. "
        "If data is insufficient, say so in caveats. "
        "Respond with a single JSON object with exactly these string fields: "
        "summary, trends, anomalies, caveats."
    )
    user = (
        "Based on the following JSON context, produce the JSON object.\n\n"
        f"{context_json}"
    )

    model = os.getenv("OPENAI_MODEL", OPENAI_MODEL_DEFAULT).strip() or OPENAI_MODEL_DEFAULT

    try:
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
            max_tokens=config.AI_SUMMARY_MAX_OUTPUT_TOKENS,
            temperature=0.3,
        )
        content = response.choices[0].message.content or "{}"
        parsed = json.loads(content)
        return _normalize_parsed(parsed)
    except json.JSONDecodeError:
        return _empty_summary("AI response was not valid JSON.")
    except Exception as e:
        msg = _truncate(str(e), 300)
        return {
            "summary": "AI summary could not be generated due to an API or network error.",
            "trends": "",
            "anomalies": "",
            "caveats": msg,
        }
