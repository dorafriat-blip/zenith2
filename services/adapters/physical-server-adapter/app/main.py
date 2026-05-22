from __future__ import annotations
import json, os
from contextlib import asynccontextmanager
import httpx, structlog
from fastapi import FastAPI
from .physical_adapter import PhysicalAdapter

logger = structlog.get_logger()
ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8088"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9098"))
_adapter = None


@asynccontextmanager
async def lifespan(app):
    global _adapter
    # PHYSICAL_DEVICES = JSON array: [{"name":"srv01","host":"192.168.1.10","username":"admin","password":"pass"}]
    devices_raw = os.environ.get("PHYSICAL_DEVICES", "[]")
    try:
        devices = json.loads(devices_raw)
    except Exception:
        logger.error("physical_adapter.invalid_devices_json")
        yield
        return

    if not devices:
        logger.warning("physical_adapter.no_devices_configured")
        yield
        return

    _adapter = PhysicalAdapter(ADAPTER_ID, devices, NATS_URL, NATS_PASSWORD)
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as c:
            await c.post("/api/v1/adapters", json={
                "id": ADAPTER_ID, "name": _adapter.name, "type": "physical",
                "container_name": "physical-server-adapter",
                "endpoint": f"http://physical-server-adapter:{PORT}",
                "metrics_endpoint": f"http://physical-server-adapter:{METRICS_PORT}/metrics",
            })
    except Exception as e:
        logger.warning("physical.register_failed", error=str(e))
    await _adapter.startup()
    app.mount("/", _adapter.create_app())
    yield
    await _adapter.shutdown()


app = FastAPI(title="Zenith Physical Server Adapter", lifespan=lifespan, docs_url=None)
