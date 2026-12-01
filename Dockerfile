# Research staging container. The optional local E5/mDeBERTa checkpoints are NOT bundled.
FROM node:22-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=staging \
    AIML24_FRONTEND_DIST=/opt/aiml24/frontend/dist \
    PORT=8000
WORKDIR /opt/aiml24
RUN useradd --create-home --uid 10001 app && \
    pip install --no-cache-dir uv==0.9.18
COPY pyproject.toml uv.lock README.md ./
COPY src/ ./src/
RUN uv sync --locked --no-dev --no-editable && \
    chown -R app:app /opt/aiml24
COPY --from=frontend --chown=app:app /app/frontend/dist/ ./frontend/dist/
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec /opt/aiml24/.venv/bin/uvicorn aiml24.workbench.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
