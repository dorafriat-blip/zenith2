from __future__ import annotations

import os
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI, Query
from fastapi.responses import PlainTextResponse

from .scraper import start_scraper, stop_scraper

logger = structlog.get_logger()

VICTORIA_METRICS_URL = os.environ.get("VICTORIA_METRICS_URL", "http://victoria-metrics:8428")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await start_scraper()
    logger.info("metrics_service.startup")
    yield
    await stop_scraper()


app = FastAPI(title="Zenith Metrics Service", lifespan=lifespan, docs_url=None)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "metrics-service"}


@app.post("/api/v1/metrics/query")
async def proxy_query(promql: str, start: str | None = None, end: str | None = None, step: str = "60s") -> dict:
    """PromQL passthrough to VictoriaMetrics."""
    params = {"query": promql, "step": step}
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    async with httpx.AsyncClient(base_url=VICTORIA_METRICS_URL, timeout=30.0) as client:
        resp = await client.get("/api/v1/query_range", params=params)
        resp.raise_for_status()
        return resp.json()


@app.get("/api/v1/metrics/entities/{entity_id}")
async def entity_metrics(entity_id: str, metric: str = Query(...), duration: str = "1h") -> dict:
    promql = f'{metric}{{entity_id="{entity_id}"}}'
    params = {"query": promql, "start": f"now-{duration}", "end": "now", "step": "60s"}
    async with httpx.AsyncClient(base_url=VICTORIA_METRICS_URL, timeout=30.0) as client:
        resp = await client.get("/api/v1/query_range", params=params)
        if resp.status_code != 200:
            return {"data": {"result": []}}
        return resp.json()
