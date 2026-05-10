# ── Stage 1: Build Vue3 frontend ─────────────────────────────────────────────
FROM node:20-alpine AS frontend-builder

WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --frozen-lockfile 2>/dev/null || npm install

COPY frontend/ .

# Skip type-check for build speed
RUN sed -i 's/"build": "vue-tsc.*"/"build": "vite build"/' package.json 2>/dev/null || true
RUN npx vite build

# ── Stage 2: Python API gateway ───────────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY services/api-gateway/pyproject.toml .
RUN pip install --no-cache-dir .

COPY services/api-gateway/app/ ./app/

# Copy built frontend into static dir
COPY --from=frontend-builder /frontend/dist ./app/static/

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
