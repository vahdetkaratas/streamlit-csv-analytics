"""Tests for visualization layer (M3)."""

import pandas as pd

from src.visualize import (
    build_chart_html,
    chart_html_pair_for_streamlit_and_report,
    get_charts_for_schema,
)
from src.profile import profile_schema


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_date": ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"],
            "region": ["EU", "US", "EU", "US"],
            "category": ["A", "A", "B", "B"],
            "sales": [100, 120, 90, 140],
            "quantity": [2, 3, 1, 4],
        }
    )


def test_get_charts_for_schema_returns_specs():
    df = _sample_df()
    schema = profile_schema(df)
    specs = get_charts_for_schema(df, schema)
    assert len(specs) > 0
    assert len(specs) <= 6
    assert all("chart_type" in s for s in specs)


def test_build_chart_html_returns_embedded_plotly_html():
    df = _sample_df()
    schema = profile_schema(df)
    specs = get_charts_for_schema(df, schema)
    html = build_chart_html(df, specs[0])
    assert isinstance(html, str)
    assert "<div" in html
    assert "plotly" in html.lower()


def test_chart_pair_report_fragment_skips_cdn_script():
    df = _sample_df()
    schema = profile_schema(df)
    specs = get_charts_for_schema(df, schema)
    embed, report_frag = chart_html_pair_for_streamlit_and_report(df, specs[0])
    assert "cdn.plot.ly" in embed or "plotly" in embed.lower()
    assert 'src="https://cdn.plot.ly' not in report_frag and "src='https://cdn.plot.ly" not in report_frag
    assert "#4f46e5" in embed or "#4f46e5" in report_frag


def test_empty_df_has_no_charts():
    df = pd.DataFrame()
    schema = profile_schema(df)
    specs = get_charts_for_schema(df, schema)
    assert specs == []
