FROM python:3.11-slim AS builder
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
RUN useradd --create-home appuser
COPY --from=builder /venv /venv
WORKDIR /app
COPY --chown=appuser . .
RUN chown appuser /app
ENV PATH=/venv/bin:$PATH PYTHONPATH=/app/src
USER appuser
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]