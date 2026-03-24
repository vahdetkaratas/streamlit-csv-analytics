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

# First Streamlit command on every run — must run before any other st.* (sidebar, title, …) or the tab stays "Streamlit".
st.set_page_config(
    page_title="CSV Insight Report",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

config.ensure_env_loaded()

from src.load import load_csv
from src.profile import profile_schema, profile_stats
from src.visualize import chart_html_pair_for_streamlit_and_report, get_charts_for_schema
from src.ai_summary import generate_summary
from src.report import render_report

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
_SS_DEMO = "_bundled_demo_key"  # "sales" | "marketing" | "customer"

_DEMO_PATHS = {
    "sales": lambda: config.path_demo_sales(),
    "marketing": lambda: config.path_demo_marketing(),
    "customer": lambda: config.path_demo_customer(),
}


def _upload_fingerprint(uploaded_file) -> str | None:
    if uploaded_file is None:
        return None
    return f"{uploaded_file.name}:{uploaded_file.size}"


def _demo_fingerprint(demo_key: str) -> str | None:
    fn = _DEMO_PATHS.get(demo_key)
    if fn is None:
        return None
    p = fn()
    if not p.is_file():
        return None
    meta = p.stat()
    return f"demo:{demo_key}:{meta.st_mtime_ns}:{meta.st_size}"


def _resolve_csv_source(uploaded, demo_key: str | None):
    """
    Returns (display_name, raw_bytes) or (None, None) if nothing selected.
    Upload takes precedence over bundled demo.
    """
    if uploaded is not None:
        return uploaded.name, uploaded.getvalue()
    if demo_key:
        fn = _DEMO_PATHS.get(demo_key)
        if fn is None:
            return None, None
        p = fn()
        if not p.is_file():
            return None, None
        return p.name, p.read_bytes()
    return None, None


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


def _render_sidebar(access_password: str) -> None:
    """Pitch + trust + optional password gate (password section last)."""
    with st.sidebar:
        st.markdown("### CSV Insight Report")
        st.caption(
            "Turn business CSVs into charts, data-quality notes, and an optional AI executive summary. "
            "Export one polished HTML for stakeholders."
        )
        st.divider()
        st.markdown("**What you get**")
        st.markdown(
            "- **Smart charts** — up to 6 Plotly visuals (line, bar, pie, scatter, grouped bar)\n"
            "- **Quality hints** — nulls, flat fields, IQR outliers, date skew, and more\n"
            "- **AI brief** — summary · trends · anomalies · caveats from **aggregates only** (no raw rows in the model)\n"
            "- **One download** — self-contained `insight_report.html`"
        )
        st.divider()
        st.markdown("**Why it’s safe to try**")
        st.caption(
            "OpenAI is optional. Without an API key you still get profiling, charts, and export. "
            "Bundled samples need no upload."
        )
        repo = config.project_repo_url()
        if repo:
            st.markdown(f"[🔗 **Source on GitHub**]({repo})")
        st.caption("Stack: Python · Pandas · Plotly · Streamlit · OpenAI (optional)")

        if access_password:
            st.divider()
            st.markdown("**Protected demo**")
            st.text_input("Password", type="password", key="_gate_pw_input")
            if st.button("Unlock"):
                entered = st.session_state.get("_gate_pw_input") or ""
                if config.demo_password_matches(entered, access_password):
                    st.session_state[_SS_ACCESS] = True
                    st.success("Unlocked for this session.")
                    st.rerun()
                else:
                    st.error("Incorrect password.")

        _footer = config.app_footer_text()
        if _footer:
            st.divider()
            st.caption(_footer)


_pwd = config.app_access_password()
st.session_state.setdefault(_SS_ACCESS, not bool(_pwd))
_render_sidebar(_pwd)

if _pwd and not st.session_state.get(_SS_ACCESS):
    st.warning("This demo is password-protected. Use the **sidebar** to enter the password.")
    st.stop()

st.markdown(
    """
<style>
.insight-hero {
  padding: 1.1rem 1.35rem;
  border-radius: 0.6rem;
  border: 1px solid rgba(128, 128, 128, 0.35);
  background: linear-gradient(125deg, rgba(99, 102, 241, 0.14) 0%, rgba(16, 185, 129, 0.1) 55%, rgba(244, 63, 94, 0.06) 100%);
  margin: 0 0 1rem 0;
}
.insight-hero h1 { font-size: 1.65rem; margin: 0 0 0.4rem 0; line-height: 1.25; }
.insight-hero p { margin: 0; font-size: 1.02rem; line-height: 1.5; opacity: 0.95; }
</style>
<div class="insight-hero">
  <h1>From spreadsheet to executive-ready report</h1>
  <p>No notebooks. Upload a UTF-8 CSV <strong>or tap a sample</strong>, run analysis once, preview charts &amp; AI copy here, then download a single HTML you can email or present.</p>
</div>
""",
    unsafe_allow_html=True,
)

v1, v2, v3, v4 = st.columns(4)
with v1:
    st.metric("Charts", "Auto", help="Chosen from your column types, not a fixed template")
with v2:
    st.metric("Privacy", "Aggregates", help="AI sees statistics and chart titles, not row-level data")
with v3:
    st.metric("Export", "1× HTML", help="Self-contained report with embedded Plotly figures")
with v4:
    st.metric("Try now", "Samples", help="Sales, marketing, or customer demo CSV — no file upload")

with st.expander("How it works (30 seconds)", expanded=False):
    st.markdown(
        """
1. **Detect** — Infers column roles (date, category, numeric, id) and summarizes the dataset.  
2. **Visualize** — Builds up to six Plotly charts that fit your schema.  
3. **Flag** — Adds rule-based data-quality and anomaly hints.  
4. **Summarize** — If `OPENAI_API_KEY` is configured, requests a structured executive brief from aggregated context only.  
5. **Deliver** — Renders everything into one downloadable HTML report.  
"""
    )

st.subheader("Your data")
st.caption(
    "Pick a bundled sample (fastest for a live demo) or upload your own file, then click **Generate analysis**."
)

uploaded = st.file_uploader("CSV file", type=["csv"])

if uploaded is not None:
    st.session_state.pop(_SS_DEMO, None)

demo_key = st.session_state.get(_SS_DEMO)

if uploaded is None:
    st.markdown("**Try a sample** — instant demo for your audience (no upload, no signup).")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Sales sample", use_container_width=True):
            st.session_state[_SS_DEMO] = "sales"
            st.rerun()
    with c2:
        if st.button("Marketing sample", use_container_width=True):
            st.session_state[_SS_DEMO] = "marketing"
            st.rerun()
    with c3:
        if st.button("Customer sample", use_container_width=True):
            st.session_state[_SS_DEMO] = "customer"
            st.rerun()
    if demo_key:
        if st.button("Clear sample — use my own CSV"):
            st.session_state.pop(_SS_DEMO, None)
            st.rerun()

demo_key = st.session_state.get(_SS_DEMO)
csv_name, csv_bytes = _resolve_csv_source(uploaded, demo_key if uploaded is None else None)

fp = _upload_fingerprint(uploaded) if uploaded is not None else _demo_fingerprint(demo_key or "")
if fp != st.session_state.get(_SS_FP):
    st.session_state[_SS_FP] = fp
    _clear_cached_analysis()

if csv_name is None or csv_bytes is None:
    if demo_key:
        st.error(
            "Sample CSV is missing on the server (check that `data/demo_*` is included in the deployment image)."
        )
    else:
        st.info(
            "**Next step:** choose **Sales**, **Marketing**, or **Customer** sample above, "
            "or upload your CSV — then press **Generate analysis**."
        )
    st.stop()

max_bytes = config.max_file_size_bytes()
if len(csv_bytes) > max_bytes:
    st.error(
        f"File too large (**{len(csv_bytes):,}** bytes). Maximum is **{config.MAX_FILE_SIZE_MB} MB** "
        f"(`MAX_FILE_SIZE_MB`). Choose a smaller CSV or raise the limit only if your server can handle it."
    )
    st.stop()

_src_note = " (bundled sample)" if demo_key and uploaded is None else ""
st.caption(f"Selected: **{csv_name}** ({len(csv_bytes):,} bytes){_src_note}")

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
            f.write(csv_bytes)
            path = Path(f.name)
        try:
            with st.spinner("Running analysis… (OpenAI call only happens during this step)"):
                df = load_csv(path)
                schema = profile_schema(df)
                stats = profile_stats(df, schema)
                chart_specs = get_charts_for_schema(df, schema)
                _pairs = [chart_html_pair_for_streamlit_and_report(df, s) for s in chart_specs]
                charts_html = [p[0] for p in _pairs]
                charts_for_report = [p[1] for p in _pairs]
                ai_summary = generate_summary(
                    {"schema": schema, "stats": stats},
                    [s.get("title", f"Chart {i}") for i, s in enumerate(chart_specs)],
                )
                html = render_report(
                    dataset_summary=schema,
                    charts_html=charts_for_report,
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
    st.info(
        "**Presenter tip:** open the downloaded HTML in a full browser tab (or attach it to email) "
        "for a cleaner walkthrough than the in-app preview tiles."
    )
