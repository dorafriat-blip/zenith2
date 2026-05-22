from __future__ import annotations
import json, os
from contextlib import asynccontextmanager
import httpx, structlog
from fastapi import FastAPI
from .veeam_adapter import VeeamAdapter

logger = structlog.get_logger()
ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8085"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9095"))
_adapter = None

@asynccontextmanager
async def lifespan(app):
    global _adapter
    host = os.environ.get("VEEAM_HOST", "")
    username = os.environ.get("VEEAM_USERNAME", "")
    password = os.environ.get("VEEAM_PASSWORD", "")
    api_version = os.environ.get("VEEAM_API_VERSION", "1.3-rev1")
    if not host:
        logger.warning("veeam_adapter.no_host_configured"); yield; return
    _adapter = VeeamAdapter(ADAPTER_ID, host, username, password, NATS_URL, NATS_PASSWORD, api_version=api_version)
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as c:
            await c.post("/api/v1/adapters", json={"id": ADAPTER_ID, "name": _adapter.name, "type": "veeam",
                "container_name": "veeam-adapter", "endpoint": f"http://veeam-adapter:{PORT}",
                "metrics_endpoint": f"http://veeam-adapter:{METRICS_PORT}/metrics"})
    except Exception as e:
        logger.warning("veeam.register_failed", error=str(e))
    await _adapter.startup()
    app.mount("/", _adapter.create_app())
    yield
    await _adapter.shutdown()

app = FastAPI(title="Zenith Veeam Adapter", lifespan=lifespan, docs_url=None)
