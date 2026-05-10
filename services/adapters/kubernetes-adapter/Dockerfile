FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY services/adapters/_base/ /sdk/
RUN pip install --no-cache-dir /sdk
COPY services/adapters/kubernetes-adapter/pyproject.toml .
RUN pip install --no-cache-dir . || true
COPY services/adapters/kubernetes-adapter/app/ ./app/
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8082", "--no-access-log"]
