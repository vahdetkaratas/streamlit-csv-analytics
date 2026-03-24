# AI Data Analysis App — production-oriented image
FROM python:3.12-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY templates ./templates
COPY .streamlit ./.streamlit
# Bundled demo CSVs for live demos (Sales / Marketing / Customer — “try without upload”)
COPY data ./data

EXPOSE 8501

# Run as non-root
RUN useradd --create-home --shell /bin/bash appuser && chown -R appuser:appuser /app
USER appuser

CMD ["streamlit", "run", "src.app", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]
