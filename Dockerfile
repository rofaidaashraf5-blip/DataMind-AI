# DataMind AI - one container: FastAPI serves the API and the exported Next.js UI.
# Stage 1 builds the frontend as a static export.
FROM node:20-alpine AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1 \
    STATIC_EXPORT=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2 runs the API with the exported UI mounted at /
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATAMIND_DATA_DIR=/app/data \
    LLM_PROVIDER=gemini \
    PORT=8000
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY backend/ /app/
COPY --from=web /web/out /app/static
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD curl -fsS http://127.0.0.1:${PORT}/api/health || exit 1
CMD ["sh", "-c", "uvicorn serve:app --host 0.0.0.0 --port ${PORT:-8000}"]
