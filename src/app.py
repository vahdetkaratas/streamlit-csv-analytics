"""
Streamlit app: upload → explicit Generate → preview → download.
Expensive work (charts + OpenAI) runs only when the user clicks Generate analysis.
"""

import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st
import streamlit.components.v1 as components

from src import config
from src.load import load_csv
from src.profile import profile_schema, profile_stats
from src.visualize import get_charts_for_schema, build_chart_html
from src.ai_summary import generate_summary
from src.report import render_report

config.ensure_env_loaded()

# Session keys for cached analysis (same upload fingerprint → no re-run until Generate again)
_SS_FP = "_upload_fingerprint"
_SS_READY = "analysis_ready"
_SS_HTML = "report_html"
_SS_AI = "ai_summary"
_SS_SCHEMA = "schema"
_SS_CHARTS = "charts_html"
_SS_HINTS = "anomaly_hints"
_SS_ERR = "analyze_error"
_SS_ACCESS = "_demo_access_ok"
_SS_RUNS = "_demo_analysis_runs"


def _upload_fingerprint(uploaded_file) -> str | None:
    if uploaded_file is None:
        return None
    return f"{uploaded_file.name}:{uploaded_file.size}"


def _clear_cached_analysis():
    for k in (
        _SS_READY,
        _SS_HTML,
        _SS_AI,
        _SS_SCHEMA,
        _SS_CHARTS,
        _SS_HINTS,
        _SS_ERR,
    ):
        st.session_state.pop(k, None)


st.set_page_config(page_title="AI Data Analysis", layout="wide")

# Optional shared-secret gate for public demos (APP_ACCESS_PASSWORD).
_pwd = config.app_access_password()
if _pwd:
    st.session_state.setdefault(_SS_ACCESS, False)
    with st.sidebar:
        st.markdown("**Demo access**")
        st.text_input("Password", type="password", key="_gate_pw_input")
        if st.button("Unlock"):
            entered = st.session_state.get("_gate_pw_input") or ""
            if config.demo_password_matches(entered, _pwd):
                st.session_state[_SS_ACCESS] = True
                st.success("Unlocked for this session.")
                st.rerun()
            else:
                st.error("Incorrect password.")
    if not st.session_state.get(_SS_ACCESS):
        st.warning("This demo is password-protected. Enter the password in the **sidebar** to continue.")
        st.stop()

st.title("AI Data Analysis")
st.markdown(
    "Upload a **CSV** (UTF-8). Click **Generate analysis** to profile your data, "
    "build charts, and (if configured) request a short AI executive summary. "
    "**Preview results here**, then download the full HTML report when you are ready."
)

uploaded = st.file_uploader("CSV file", type=["csv"])

fp = _upload_fingerprint(uploaded)
if fp != st.session_state.get(_SS_FP):
    st.session_state[_SS_FP] = fp
    _clear_cached_analysis()

if uploaded is None:
    st.info("Choose a CSV file to begin.")
    st.stop()

max_bytes = config.max_file_size_bytes()
if uploaded.size > max_bytes:
    st.error(
        f"File too large (**{uploaded.size:,}** bytes). Maximum is **{config.MAX_FILE_SIZE_MB} MB** "
        f"(`MAX_FILE_SIZE_MB`). Choose a smaller CSV or raise the limit only if your server can handle it."
    )
    st.stop()

st.caption(f"Selected: **{uploaded.name}** ({uploaded.size:,} bytes)")

col_btn, col_status = st.columns([1, 2])
with col_btn:
    run_analysis = st.button("Generate analysis", type="primary")
with col_status:
    if st.session_state.get(_SS_READY):
        st.success("Analysis complete — preview below. Download the report anytime.")

if run_analysis:
    _max_runs = config.demo_max_analysis_runs_per_session()
    if _max_runs is not None and st.session_state.get(_SS_RUNS, 0) >= _max_runs:
        st.error(
            f"Demo limit reached (**{_max_runs}** analysis runs per browser session). "
            "This protects shared hosting from repeated heavy use. Open a new private window only if your host allows it."
        )
    else:
        _clear_cached_analysis()
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            f.write(uploaded.getvalue())
            path = Path(f.name)
        try:
            with st.spinner("Running analysis… (OpenAI call only happens during this step)"):
                df = load_csv(path)
                schema = profile_schema(df)
                stats = profile_stats(df, schema)
                chart_specs = get_charts_for_schema(df, schema)
                charts_html = [build_chart_html(df, s) for s in chart_specs]
                ai_summary = generate_summary(
                    {"schema": schema, "stats": stats},
                    [s.get("title", f"Chart {i}") for i, s in enumerate(chart_specs)],
                )
                html = render_report(
                    dataset_summary=schema,
                    charts_html=charts_html,
                    anomaly_notes=stats.get("anomaly_hints", []),
                    ai_summary=ai_summary,
                )
            st.session_state[_SS_HTML] = html
            st.session_state[_SS_AI] = ai_summary
            st.session_state[_SS_SCHEMA] = schema
            st.session_state[_SS_CHARTS] = charts_html
            st.session_state[_SS_HINTS] = list(stats.get("anomaly_hints", []))
            st.session_state[_SS_READY] = True
            st.session_state.pop(_SS_ERR, None)
            st.session_state[_SS_RUNS] = st.session_state.get(_SS_RUNS, 0) + 1
        except Exception as e:
            st.session_state[_SS_ERR] = str(e)
            st.session_state[_SS_READY] = False
        finally:
            path.unlink(missing_ok=True)

if st.session_state.get(_SS_ERR):
    st.error(st.session_state[_SS_ERR])

if st.session_state.get(_SS_READY):
    st.divider()
    schema = st.session_state[_SS_SCHEMA]
    charts_html = st.session_state[_SS_CHARTS]

    st.subheader("1. Dataset overview")
    m1, m2, m3 = st.columns(3)
    m1.metric("Rows", f"{schema.get('rows', 0):,}" if isinstance(schema.get("rows"), int) else "—")
    m2.metric("Columns", len(schema.get("columns") or []))
    m3.metric("Charts in report", len(charts_html))

    st.subheader("2. Chart previews")
    previews = [h for h in charts_html[:2] if h]
    if previews:
        st.caption("First two charts from the report (full set is in the download).")
        for block in previews:
            components.html(block, height=440, scrolling=True)
    else:
        st.caption("No charts produced for this file (e.g. empty data or unsupported columns).")

    st.subheader("3. AI summary preview")
    ai = st.session_state[_SS_AI]
    st.markdown(f"**Summary:** {ai.get('summary') or '—'}")
    st.markdown(f"**Trends:** {ai.get('trends') or '—'}")
    st.markdown(f"**Anomalies:** {ai.get('anomalies') or '—'}")
    st.markdown(f"**Caveats:** {ai.get('caveats') or '—'}")

    hints = st.session_state.get(_SS_HINTS) or []
    if hints:
        st.subheader("4. Data quality notes")
        for note in hints:
            st.markdown(f"- {note}")

    st.divider()
    st.download_button(
        "Download full HTML report",
        st.session_state[_SS_HTML],
        file_name="insight_report.html",
        mime="text/html",
        type="primary",
    )
