# Marzouk — a storefront that fits on one small box.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MARZOUK_DB=/app/data/marzouk.db

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data/seed.json ./data/seed.json
COPY data/orders_seed.json ./data/orders_seed.json

# Build the SQLite catalogue at image build time so the first request is warm.
RUN python -c "from app import db; db.init_db()"

# Hugging Face Spaces runs containers as uid 1000.
RUN useradd --create-home --uid 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1"]
