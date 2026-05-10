from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI

from .network_adapter import NetworkAdapter

logger = structlog.get_logger()

ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8084"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9094"))

_adapter: NetworkAdapter | None = None


async def _load_devices() -> list[dict]:
    """Load device list from NETWORK_DEVICES_JSON env or vault."""
    devices_json = os.environ.get("NETWORK_DEVICES_JSON", "")
    secret_ref = os.environ.get("NETWORK_SECRET_REF", "")

    if secret_ref:
        try:
            async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=5.0) as client:
                resp = await client.get(f"/secrets/{secret_ref}/value")
                if resp.status_code == 200:
                    devices_json = resp.json()["value"]
        except Exception as exc:
            logger.warning("network.vault_fetch_failed", error=str(exc))

    if devices_json:
        return json.loads(devices_json)

    # Fallback: single device from env
    host = os.environ.get("NETWORK_HOST", "")
    if host:
        return [{
            "host": host,
            "hostname": os.environ.get("NETWORK_HOSTNAME", host),
            "username": os.environ.get("NETWORK_USERNAME", "admin"),
            "password": os.environ.get("NETWORK_PASSWORD", ""),
            "device_type": os.environ.get("NETWORK_DEVICE_TYPE", "cisco_ios"),
            "port": int(os.environ.get("NETWORK_PORT", "22")),
        }]
    return []


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _adapter
    devices = await _load_devices()

    if not devices:
        logger.warning("network_adapter.no_devices_configured")
        yield
        return

    _adapter = NetworkAdapter(
        adapter_id=ADAPTER_ID,
        devices=devices,
        nats_url=NATS_URL,
        nats_password=NATS_PASSWORD,
    )

    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as client:
            await client.post("/api/v1/adapters", json={
                "id": ADAPTER_ID, "name": _adapter.name, "type": "network",
                "container_name": "network-adapter",
                "endpoint": f"http://network-adapter:{PORT}",
                "metrics_endpoint": f"http://network-adapter:{METRICS_PORT}/metrics",
                "reconcile_interval_seconds": 600,
            })
    except Exception as exc:
        logger.warning("network.register_failed", error=str(exc))

    await _adapter.startup()
    logger.info("network_adapter.ready", adapter_id=ADAPTER_ID, devices=len(devices))

    adapter_app = _adapter.create_app()
    app.mount("/", adapter_app)

    yield
    await _adapter.shutdown()


app = FastAPI(title="Zenith Network Adapter", lifespan=lifespan, docs_url=None)
