"""
Generate static HTML sample reports for portfolio demos (sales, marketing, customer).
Run from project root: python scripts/generate_sample_reports.py

Uses aggregated context only for AI summary (same as app). Without OPENAI_API_KEY,
the AI section will show the configured fallback text.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import config
from src.load import load_csv
from src.profile import profile_schema, profile_stats
from src.visualize import chart_html_pair_for_streamlit_and_report, get_charts_for_schema
from src.ai_summary import generate_summary
from src.report import render_report


DEMOS = [
    ("sales", config.path_demo_sales(), "insight_report_sales.html"),
    ("marketing", config.path_demo_marketing(), "insight_report_marketing.html"),
    ("customer", config.path_demo_customer(), "insight_report_customer.html"),
]


def main() -> None:
    out_dir = ROOT / "data" / "sample_reports"
    out_dir.mkdir(parents=True, exist_ok=True)

    for name, csv_path, out_name in DEMOS:
        if not csv_path.exists():
            print(f"Skip {name}: missing {csv_path}")
            continue
        df = load_csv(csv_path)
        schema = profile_schema(df)
        stats = profile_stats(df, schema)
        chart_specs = get_charts_for_schema(df, schema)
        charts_html = [chart_html_pair_for_streamlit_and_report(df, s)[1] for s in chart_specs]
        chart_titles = [s.get("title", f"Chart {i}") for i, s in enumerate(chart_specs)]
        ai_summary = generate_summary(
            {"schema": schema, "stats": stats},
            chart_titles,
        )
        html = render_report(
            dataset_summary=schema,
            charts_html=charts_html,
            anomaly_notes=stats.get("anomaly_hints", []),
            ai_summary=ai_summary,
        )
        out_path = out_dir / out_name
        out_path.write_text(html, encoding="utf-8")
        print(f"Wrote {out_path}")

    print("Done.")


if __name__ == "__main__":
    main()
