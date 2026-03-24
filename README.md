# AI Data Analysis App

**Service:** Business Data Analysis & Insight Reporting — upload a CSV, get charts, anomaly notes, and an AI executive summary in a downloadable HTML report.

---

## What you get (deliverables)

| Deliverable | Description |
|-------------|-------------|
| **Dataset summary** | Row count, columns, detected types (date, category, numeric, id) |
| **Charts** | Up to 6 Plotly charts (line, bar, pie, scatter, grouped bar) with smart defaults |
| **Anomaly / trend notes** | Rule-based hints (nulls, constants, IQR outliers, single row, etc.) |
| **AI executive summary** | Structured sections: summary, trends, anomalies, caveats (OpenAI; metric-grounded) |
| **Export** | Single HTML report download |

---

## Limitations (tell clients)

- **Best for:** Sales, marketing, and customer-behavior style CSVs. Niche domains are less reliable.
- **Format:** CSV, UTF-8. Typical size: up to **10 MB** and **100,000 rows** (configurable via `MAX_FILE_SIZE_MB` / `MAX_ROWS`; Streamlit upload cap is in `.streamlit/config.toml`).
- **AI:** Uses **aggregates only** in the prompt (no raw rows). Summary is an aid, not a substitute for judgment.
- **No API key:** Report still generates; the AI block explains that `OPENAI_API_KEY` is missing.

---

## Quick start

```bash
cd 8_ai_data_analysis_app   # or your clone path
python -m pip install -r requirements.txt
cp .env.example .env        # then edit .env and set OPENAI_API_KEY
streamlit run src.app
```

On Windows, use `copy .env.example .env` instead of `cp`.

Open the app, upload a CSV **or use a bundled Sales / Marketing / Customer sample** (no file needed), click **Generate analysis**, review the on-page preview, then **Download full HTML report** if you want the export. For Docker, include the `data/` folder in the image (see `Dockerfile`) so live demos work.

**Configuration:** Process environment (Docker, systemd, `export`) overrides a local project-root `.env`. See `.env.example` for optional **public demo** settings (`APP_ACCESS_PASSWORD`, `DEMO_MAX_ANALYSIS_RUNS_PER_SESSION`), **sidebar GitHub link** (`PROJECT_REPO_URL`), and **footer / attribution** (`APP_FOOTER_TEXT` — shown in the sidebar and on downloaded HTML reports).

---

## Demo data & sample reports

| Sector | CSV | Sample HTML (regenerate anytime) |
|--------|-----|----------------------------------|
| Sales | `data/demo_sales/sales.csv` | `data/sample_reports/insight_report_sales.html` |
| Marketing | `data/demo_marketing/campaign.csv` | `data/sample_reports/insight_report_marketing.html` |
| Customer | `data/demo_customer/behavior.csv` | `data/sample_reports/insight_report_customer.html` |

```bash
python scripts/generate_sample_reports.py
```

---

## Tests

```bash
python -m pytest tests/ -v
```

---

## Tech stack

Python, pandas, Plotly, Streamlit, Jinja2, OpenAI API (optional for local demo HTML).

---

## Deployment (VPS)

Use **Docker Compose + Nginx + HTTPS** on your VPS. Step-by-step guide: **[docs/DEPLOY.md](docs/DEPLOY.md)** (`Dockerfile`, `docker-compose.yml`).

---

## Project layout (overview)

| Path | Role |
|------|------|
| `docs/DEPLOY.md` | VPS deployment (Nginx, SSL, systemd option) |
| `Dockerfile`, `docker-compose.yml` | Container run |
| `src/app.py` | Streamlit entrypoint |
| `src/load.py`, `profile.py`, `visualize.py`, `ai_summary.py`, `report.py` | Pipeline |
| `src/config.py` | Limits and defaults |
| `templates/report.html` | HTML report template |
| `data/demo_*` | Sample CSVs |
| `scripts/generate_sample_reports.py` | Build sample HTML reports |
