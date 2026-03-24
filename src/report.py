"""
Export report page (HTML). Uses templates/report.html and Jinja2.
"""

from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from . import config

def render_report(
    dataset_summary: dict,
    charts_html: list[str],
    anomaly_notes: list,
    ai_summary: dict,
    output_path: Path | None = None,
) -> str:
    """Render full report HTML. Returns HTML string; optionally writes to output_path."""
    root = config.project_root()
    env = Environment(loader=FileSystemLoader(root / "templates"))
    template = env.get_template("report.html")
    html = template.render(
        dataset_summary=dataset_summary,
        charts_html=charts_html,
        anomaly_notes=anomaly_notes,
        ai_summary=ai_summary,
        footer_attribution=config.app_footer_text(),
        plotly_cdn_url=config.PLOTLY_CDN_JS,
    )
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")
    return html
