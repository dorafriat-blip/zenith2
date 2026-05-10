from __future__ import annotations
import os
from contextlib import asynccontextmanager
import httpx, structlog
from fastapi import FastAPI
from .k10_adapter import K10Adapter

logger = structlog.get_logger()
ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8086"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9096"))
_adapter = None

@asynccontextmanager
async def lifespan(app):
    global _adapter
    endpoint = os.environ.get("K10_ENDPOINT", "")
    token = os.environ.get("K10_TOKEN", "")
    if not endpoint:
        logger.warning("k10_adapter.no_endpoint_configured")
        yield
        return
    _adapter = K10Adapter(ADAPTER_ID, endpoint, token, NATS_URL, NATS_PASSWORD)
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as c:
            await c.post("/api/v1/adapters", json={"id": ADAPTER_ID, "name": _adapter.name, "type": "k10",
                "container_name": "k10-adapter", "endpoint": f"http://k10-adapter:{PORT}",
                "metrics_endpoint": f"http://k10-adapter:{METRICS_PORT}/metrics"})
    except Exception as e:
        logger.warning("k10.register_failed", error=str(e))
    await _adapter.startup()
    app.mount("/", _adapter.create_app())
    yield
    await _adapter.shutdown()

app = FastAPI(title="Zenith K10 Adapter", lifespan=lifespan, docs_url=None)
