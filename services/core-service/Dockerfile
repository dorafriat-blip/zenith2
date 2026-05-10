FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install adapter SDK (available when build context = project root)
COPY services/adapters/_base/ /sdk/
RUN pip install --no-cache-dir /sdk

COPY services/core-service/pyproject.toml .
RUN pip install --no-cache-dir .

COPY services/core-service/app/ ./app/
COPY services/core-service/alembic.ini ./alembic.ini

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--no-access-log"]
