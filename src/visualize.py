"""
Chart library: Plotly charts with smart defaults by detected schema.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from . import config

# Distinct, report-aligned palette (avoids broken #000001-style placeholder colors in exports)
CHART_PALETTE: list[str] = [
    "#4f46e5",
    "#0ea5e9",
    "#10b981",
    "#f59e0b",
    "#ec4899",
    "#8b5cf6",
    "#14b8a6",
    "#f97316",
]

ACCENT_PRIMARY = "#4f46e5"
CHART_HEIGHT = 460


def _cols_by_type(schema: dict, column_type: str) -> list[str]:
    return [c for c, t in schema.get("column_types", {}).items() if t == column_type]


def _apply_base_layout(fig: go.Figure, height: int = CHART_HEIGHT) -> None:
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="white",
        plot_bgcolor="#fafafa",
        font=dict(family="Segoe UI, system-ui, sans-serif", size=12, color="#0f172a"),
        title=dict(font=dict(size=15, color="#1e1b4b"), x=0.02, xanchor="left"),
        height=height,
        margin=dict(l=56, r=28, t=56, b=56),
        hoverlabel=dict(bgcolor="white", font_size=12, font_family="system-ui, sans-serif"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#e2e8f0",
        zeroline=False,
        linecolor="#cbd5e1",
        tickfont=dict(size=11),
        title_font=dict(size=12),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#e2e8f0",
        zeroline=False,
        linecolor="#cbd5e1",
        tickfont=dict(size=11),
        title_font=dict(size=12),
    )


def get_charts_for_schema(df: pd.DataFrame, schema: dict, max_charts: int = 6) -> list[dict]:
    """
    Build chart specs from dataframe + schema.
    Returns up to 6 chart specs using line, bar, pie, scatter, grouped bar.
    """
    if df is None or schema is None or len(df) == 0:
        return []

    date_cols = _cols_by_type(schema, config.COLUMN_TYPE_DATE)
    num_cols = _cols_by_type(schema, config.COLUMN_TYPE_NUMERIC)
    cat_cols = _cols_by_type(schema, config.COLUMN_TYPE_CATEGORY)

    specs: list[dict] = []

    if date_cols and num_cols:
        specs.append(
            {
                "chart_type": config.CHART_LINE,
                "x": date_cols[0],
                "y": num_cols[0],
                "title": f"Trend of {num_cols[0]} over {date_cols[0]}",
            }
        )

    if cat_cols and num_cols:
        specs.append(
            {
                "chart_type": config.CHART_BAR,
                "x": cat_cols[0],
                "y": num_cols[0],
                "agg": "mean",
                "title": f"Average {num_cols[0]} by {cat_cols[0]}",
            }
        )

    if cat_cols:
        specs.append(
            {
                "chart_type": config.CHART_PIE,
                "names": cat_cols[0],
                "title": f"Distribution of {cat_cols[0]}",
            }
        )

    if len(num_cols) >= 2:
        specs.append(
            {
                "chart_type": config.CHART_SCATTER,
                "x": num_cols[0],
                "y": num_cols[1],
                "title": f"{num_cols[0]} vs {num_cols[1]}",
            }
        )

    if len(cat_cols) >= 2 and num_cols:
        specs.append(
            {
                "chart_type": config.CHART_GROUPED_BAR,
                "x": cat_cols[0],
                "color": cat_cols[1],
                "y": num_cols[0],
                "agg": "mean",
                "title": f"Average {num_cols[0]} by {cat_cols[0]} and {cat_cols[1]}",
            }
        )

    if num_cols and len(specs) < max_charts:
        specs.append(
            {
                "chart_type": config.CHART_BAR,
                "x": num_cols[0],
                "title": f"Distribution proxy for {num_cols[0]}",
            }
        )

    return specs[:max_charts]


def _build_figure(df: pd.DataFrame, chart_spec: dict) -> Optional[go.Figure]:
    chart_type = chart_spec.get("chart_type")

    if chart_type == config.CHART_LINE:
        x, y = chart_spec["x"], chart_spec["y"]
        work = df[[x, y]].copy()
        work[x] = pd.to_datetime(work[x], errors="coerce")
        work = work.dropna(subset=[x, y]).sort_values(x)
        if len(work) == 0:
            return None
        fig = px.line(work, x=x, y=y, title=chart_spec.get("title"))
        _apply_base_layout(fig)
        fig.update_traces(
            mode="lines+markers",
            line=dict(color=ACCENT_PRIMARY, width=2.8),
            marker=dict(size=7, color=ACCENT_PRIMARY, line=dict(width=1, color="white")),
            fillcolor="rgba(79, 70, 229, 0.11)",
            fill="tozeroy",
        )
        fig.update_layout(hovermode="x unified", showlegend=False)
        fig.update_xaxes(tickformat="%b %d, %Y")
        return fig

    if chart_type == config.CHART_BAR:
        x = chart_spec.get("x")
        y = chart_spec.get("y")
        agg = chart_spec.get("agg")
        if y and agg == "mean":
            work = (
                df[[x, y]]
                .dropna(subset=[x, y])
                .groupby(x, as_index=False)[y]
                .mean()
                .sort_values(y, ascending=False)
                .head(15)
            )
            fig = px.bar(
                work,
                x=x,
                y=y,
                title=chart_spec.get("title"),
                color_discrete_sequence=CHART_PALETTE,
            )
        else:
            work = df[[x]].dropna().value_counts().head(20).reset_index(name="count")
            fig = px.bar(
                work,
                x=x,
                y="count",
                title=chart_spec.get("title"),
                color_discrete_sequence=[CHART_PALETTE[0]],
            )
        _apply_base_layout(fig)
        fig.update_traces(marker=dict(line=dict(width=0.5, color="white"), opacity=0.95))
        fig.update_layout(showlegend=False)
        return fig

    if chart_type == config.CHART_PIE:
        names = chart_spec["names"]
        work = df[[names]].dropna().value_counts().head(10).reset_index(name="count")
        if len(work) == 0:
            return None
        fig = px.pie(
            work,
            names=names,
            values="count",
            title=chart_spec.get("title"),
            color_discrete_sequence=CHART_PALETTE,
        )
        _apply_base_layout(fig)
        n = len(work)
        fig.update_traces(
            hole=0.38,
            textposition="auto",
            textinfo="percent+label",
            pull=[0.015] * n,
            marker=dict(line=dict(color="white", width=1.5)),
        )
        fig.update_layout(showlegend=True, legend=dict(orientation="v", yanchor="middle", y=0.5, x=1.02))
        return fig

    if chart_type == config.CHART_SCATTER:
        x, y = chart_spec["x"], chart_spec["y"]
        work = df[[x, y]].dropna(subset=[x, y])
        if len(work) == 0:
            return None
        fig = px.scatter(
            work,
            x=x,
            y=y,
            title=chart_spec.get("title"),
            color_discrete_sequence=[CHART_PALETTE[1]],
        )
        _apply_base_layout(fig)
        fig.update_traces(
            marker=dict(
                size=12,
                opacity=0.78,
                line=dict(width=1, color="white"),
                color=CHART_PALETTE[1],
            ),
        )
        fig.update_layout(showlegend=False)
        return fig

    if chart_type == config.CHART_GROUPED_BAR:
        x, color, y = chart_spec["x"], chart_spec["color"], chart_spec["y"]
        work = (
            df[[x, color, y]]
            .dropna(subset=[x, color, y])
            .groupby([x, color], as_index=False)[y]
            .mean()
            .sort_values(y, ascending=False)
            .head(30)
        )
        if len(work) == 0:
            return None
        fig = px.bar(
            work,
            x=x,
            y=y,
            color=color,
            barmode="group",
            title=chart_spec.get("title"),
            color_discrete_sequence=CHART_PALETTE,
        )
        _apply_base_layout(fig)
        fig.update_traces(marker=dict(line=dict(width=0.5, color="white"), opacity=0.95))
        return fig

    return None


def chart_html_pair_for_streamlit_and_report(df: pd.DataFrame, chart_spec: dict) -> tuple[str, str]:
    """
    Build figure once; return (HTML with Plotly CDN for Streamlit, HTML fragment for bundled report).
    """
    fig = _build_figure(df, chart_spec)
    if fig is None:
        return "", ""
    return (
        fig.to_html(full_html=False, include_plotlyjs="cdn"),
        fig.to_html(full_html=False, include_plotlyjs=False),
    )


def build_chart_html(
    df: pd.DataFrame,
    chart_spec: dict,
    *,
    include_plotlyjs: bool | str = True,
) -> str:
    """
    Render one Plotly chart as embeddable HTML.

    include_plotlyjs:
      - True / \"cdn\": include Plotly.js (Streamlit / standalone snippet).
      - False: fragment only — parent page loads Plotly once.
    """
    fig = _build_figure(df, chart_spec)
    if fig is None:
        return ""
    if include_plotlyjs is False:
        js_mode: bool | str = False
    elif include_plotlyjs is True:
        js_mode = "cdn"
    else:
        js_mode = include_plotlyjs
    return fig.to_html(full_html=False, include_plotlyjs=js_mode)
