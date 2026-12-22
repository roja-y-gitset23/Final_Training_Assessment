FROM python:3.11-slim AS builder
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home appuser && mkdir -p /data/uploads && chown appuser /data/uploads
COPY --from=builder /venv /venv
WORKDIR /app
COPY --chown=appuser . .
RUN chown appuser /app
ENV PATH=/venv/bin:$PATH PYTHONPATH=/app/src
USER appuser
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]