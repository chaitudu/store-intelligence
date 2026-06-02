# Store Intelligence API — production image
# Detection pipeline runs separately (GPU optional) or via pipeline service profile.
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_HOME=/app

WORKDIR ${APP_HOME}

# OpenCV runtime deps (headless)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app/ ./app/
COPY dashboard/ ./dashboard/
COPY pipeline/ ./pipeline/
COPY config/ ./config/
COPY scripts/ ./scripts/
COPY data/sample/ ./data/sample/

# Default SQLite path inside container
ENV DATABASE_URL=sqlite+aiosqlite:///./data/store_intelligence.db \
    STORE_LAYOUT_PATH=/app/config/store_layout.json \
    LOG_LEVEL=INFO

RUN mkdir -p /app/data /app/logs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
