"""
Chart library: Plotly charts with smart defaults by detected schema.
"""

import pandas as pd
import plotly.express as px

from . import config


def _cols_by_type(schema: dict, column_type: str) -> list[str]:
    return [c for c, t in schema.get("column_types", {}).items() if t == column_type]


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

    # 1) Time trend: line(date, numeric)
    if date_cols and num_cols:
        specs.append(
            {
                "chart_type": config.CHART_LINE,
                "x": date_cols[0],
                "y": num_cols[0],
                "title": f"Trend of {num_cols[0]} over {date_cols[0]}",
            }
        )

    # 2) Category comparison: bar(category, numeric mean)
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

    # 3) Category share: pie(category count)
    if cat_cols:
        specs.append(
            {
                "chart_type": config.CHART_PIE,
                "names": cat_cols[0],
                "title": f"Distribution of {cat_cols[0]}",
            }
        )

    # 4) Numeric relationship: scatter(num, num)
    if len(num_cols) >= 2:
        specs.append(
            {
                "chart_type": config.CHART_SCATTER,
                "x": num_cols[0],
                "y": num_cols[1],
                "title": f"{num_cols[0]} vs {num_cols[1]}",
            }
        )

    # 5) Grouped bar: category + second category + numeric mean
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

    # 6) Fallback numeric bar if we still have room
    if num_cols and len(specs) < max_charts:
        specs.append(
            {
                "chart_type": config.CHART_BAR,
                "x": num_cols[0],
                "title": f"Distribution proxy for {num_cols[0]}",
            }
        )

    return specs[:max_charts]


def build_chart_html(df: pd.DataFrame, chart_spec: dict) -> str:
    """Render one Plotly chart as embeddable HTML."""
    chart_type = chart_spec.get("chart_type")

    if chart_type == config.CHART_LINE:
        x, y = chart_spec["x"], chart_spec["y"]
        work = df[[x, y]].copy()
        work[x] = pd.to_datetime(work[x], errors="coerce")
        work = work.dropna(subset=[x, y]).sort_values(x)
        if len(work) == 0:
            return ""
        fig = px.line(work, x=x, y=y, title=chart_spec.get("title"))

    elif chart_type == config.CHART_BAR:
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
            fig = px.bar(work, x=x, y=y, title=chart_spec.get("title"))
        else:
            work = df[[x]].dropna().value_counts().head(20).reset_index(name="count")
            fig = px.bar(work, x=x, y="count", title=chart_spec.get("title"))

    elif chart_type == config.CHART_PIE:
        names = chart_spec["names"]
        work = df[[names]].dropna().value_counts().head(10).reset_index(name="count")
        if len(work) == 0:
            return ""
        fig = px.pie(work, names=names, values="count", title=chart_spec.get("title"))

    elif chart_type == config.CHART_SCATTER:
        x, y = chart_spec["x"], chart_spec["y"]
        work = df[[x, y]].dropna(subset=[x, y])
        if len(work) == 0:
            return ""
        fig = px.scatter(work, x=x, y=y, title=chart_spec.get("title"))

    elif chart_type == config.CHART_GROUPED_BAR:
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
            return ""
        fig = px.bar(work, x=x, y=y, color=color, barmode="group", title=chart_spec.get("title"))

    else:
        return ""

    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20), height=420)
    return fig.to_html(full_html=False, include_plotlyjs="cdn")
