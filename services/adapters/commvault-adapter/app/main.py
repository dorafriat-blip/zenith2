from __future__ import annotations
import os
from contextlib import asynccontextmanager
import httpx, structlog
from fastapi import FastAPI
from .commvault_adapter import CommvaultAdapter

logger = structlog.get_logger()
ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8087"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9097"))
_adapter = None

@asynccontextmanager
async def lifespan(app):
    global _adapter
    host = os.environ.get("COMMVAULT_HOST", "")
    if not host:
        logger.warning("commvault_adapter.no_host_configured")
        yield
        return
    _adapter = CommvaultAdapter(ADAPTER_ID, host,
        os.environ.get("COMMVAULT_USERNAME", ""), os.environ.get("COMMVAULT_PASSWORD", ""),
        NATS_URL, NATS_PASSWORD)
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as c:
            await c.post("/api/v1/adapters", json={"id": ADAPTER_ID, "name": _adapter.name, "type": "commvault",
                "container_name": "commvault-adapter", "endpoint": f"http://commvault-adapter:{PORT}",
                "metrics_endpoint": f"http://commvault-adapter:{METRICS_PORT}/metrics"})
    except Exception as e:
        logger.warning("commvault.register_failed", error=str(e))
    await _adapter.startup()
    app.mount("/", _adapter.create_app())
    yield
    await _adapter.shutdown()

app = FastAPI(title="Zenith Commvault Adapter", lifespan=lifespan, docs_url=None)
