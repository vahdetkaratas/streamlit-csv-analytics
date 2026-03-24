"""
Application configuration: column/chart type constants, AI summary schema, limits, demo paths.

Environment / .env precedence (important for Docker vs local):
1. **Process environment** (Docker `environment:`, systemd `Environment=`, shell `export`) — always wins.
2. **Project root `.env`** — loaded once by `ensure_env_loaded()` if the file exists; only fills keys that are
   not already set (`override=False`).

So: set secrets in the container/orchestrator for production; use local `.env` for convenience on a laptop.
"""

from __future__ import annotations

import hmac
import os
from pathlib import Path

# App metadata (single source for UI; keep in sync with releases / README)
APP_VERSION = "1.0.0"

# Plotly.js CDN for standalone HTML reports (fragments use include_plotlyjs=False).
# Keep roughly aligned with the `plotly` PyPI release you deploy with.
PLOTLY_CDN_JS = "https://cdn.plot.ly/plotly-3.0.0.min.js"

# ---------------------------------------------------------------------------
# Supported column types (for schema detection and chart selection)
# ---------------------------------------------------------------------------
COLUMN_TYPE_DATE = "date"
COLUMN_TYPE_CATEGORY = "category"
COLUMN_TYPE_NUMERIC = "numeric"
COLUMN_TYPE_ID = "id"  # e.g. customer_id — exclude from most charts

# ---------------------------------------------------------------------------
# Chart type constants (used by visualize.py)
# ---------------------------------------------------------------------------
CHART_LINE = "line"
CHART_BAR = "bar"
CHART_PIE = "pie"
CHART_SCATTER = "scatter"
CHART_GROUPED_BAR = "grouped_bar"

# ---------------------------------------------------------------------------
# AI summary: structured output schema (reduces hallucination)
# ---------------------------------------------------------------------------
AI_SUMMARY_KEYS = ("summary", "trends", "anomalies", "caveats")
AI_SUMMARY_MAX_OUTPUT_TOKENS = 1024  # keep summary short and cost-controlled

# ---------------------------------------------------------------------------
# Input limits (defaults; refreshed from env when ensure_env_loaded() runs)
# ---------------------------------------------------------------------------
MAX_FILE_SIZE_MB = 10
MAX_ROWS = 100_000
ENCODING = "utf-8"

# ---------------------------------------------------------------------------
# Demo / deployment guardrails (optional — see .env.example)
# ---------------------------------------------------------------------------
# APP_ACCESS_PASSWORD: if non-empty, sidebar gate before using the app.
# DEMO_MAX_ANALYSIS_RUNS_PER_SESSION: positive int = cap "Generate analysis" runs per browser session.

_dotenv_done = False


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def ensure_env_loaded() -> None:
    """
    Idempotent: load optional project-root `.env`, then refresh MAX_* limits from the environment.
    Call from the Streamlit entrypoint and before reading OpenAI keys so Docker/runtime env and `.env` align.
    """
    global _dotenv_done, MAX_FILE_SIZE_MB, MAX_ROWS
    if _dotenv_done:
        return
    _dotenv_done = True
    from dotenv import load_dotenv

    env_path = project_root() / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)
    MAX_FILE_SIZE_MB = _int_env("MAX_FILE_SIZE_MB", MAX_FILE_SIZE_MB)
    MAX_ROWS = _int_env("MAX_ROWS", MAX_ROWS)


def max_file_size_bytes() -> int:
    """Upper bound for uploads (bytes), aligned with MAX_FILE_SIZE_MB."""
    return int(MAX_FILE_SIZE_MB) * 1024 * 1024


def app_access_password() -> str:
    """If set, UI requires this password (sidebar) before uploads/analysis. Empty = no gate."""
    ensure_env_loaded()
    return os.getenv("APP_ACCESS_PASSWORD", "").strip()


def demo_max_analysis_runs_per_session() -> int | None:
    """
    If set to a positive integer, caps how many successful 'Generate analysis' runs each session may perform.
    None = unlimited (default for local use).
    """
    ensure_env_loaded()
    raw = os.getenv("DEMO_MAX_ANALYSIS_RUNS_PER_SESSION", "").strip()
    if not raw:
        return None
    try:
        n = int(raw)
        return n if n > 0 else None
    except ValueError:
        return None


def demo_password_matches(candidate: str, stored: str) -> bool:
    """Constant-length compare when lengths match; avoids trivial timing leaks for demo shared secrets."""
    if not stored:
        return True
    a = candidate.strip().encode("utf-8")
    b = stored.encode("utf-8")
    if len(a) != len(b):
        return False
    return hmac.compare_digest(a, b)


def project_repo_url() -> str | None:
    """
    Public GitHub (or other) link for the sidebar. Set PROJECT_REPO_URL in env to override; set to empty to hide.
    """
    ensure_env_loaded()
    raw = os.getenv("PROJECT_REPO_URL")
    if raw is not None and not str(raw).strip():
        return None
    if raw and str(raw).strip():
        return str(raw).strip()
    return "https://github.com/vahdetkaratas/streamlit-csv-analytics"


def app_footer_text() -> str | None:
    """
    Optional attribution line for the Streamlit sidebar and exported HTML report.
    Example: APP_FOOTER_TEXT=Vahdettin Karataş · vahdetkaratas.com
    """
    ensure_env_loaded()
    t = os.getenv("APP_FOOTER_TEXT", "").strip()
    return t or None


# ---------------------------------------------------------------------------
# Demo data paths
# ---------------------------------------------------------------------------
def path_demo_sales() -> Path:
    return project_root() / "data" / "demo_sales" / "sales.csv"


def path_demo_marketing() -> Path:
    return project_root() / "data" / "demo_marketing" / "campaign.csv"


def path_demo_customer() -> Path:
    return project_root() / "data" / "demo_customer" / "behavior.csv"
