from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI

from .netapp_adapter import NetAppAdapter

logger = structlog.get_logger()

ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8083"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9093"))
MOCK_MODE = os.environ.get("MOCK_MODE", "").lower() in ("1", "true", "yes")

_adapter: NetAppAdapter | None = None


async def _load_creds() -> tuple[str, str, str]:
    if MOCK_MODE:
        return "mock-ontap.local", "admin", "mock"

    host = os.environ.get("ONTAP_HOST", "")
    username = os.environ.get("ONTAP_USERNAME", "admin")
    password = os.environ.get("ONTAP_PASSWORD", "")
    secret_ref = os.environ.get("ONTAP_SECRET_REF", "")

    if secret_ref:
        try:
            async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=10.0) as client:
                resp = await client.get(f"/secrets/{secret_ref}/value")
                if resp.status_code == 200:
                    creds = json.loads(resp.json()["value"])
                    host = creds.get("host", host)
                    username = creds.get("username", username)
                    password = creds.get("password", password)
                else:
                    logger.warning("netapp.vault_fetch_failed", status=resp.status_code, ref=secret_ref)
        except Exception as exc:
            logger.warning("netapp.vault_fetch_failed", error=str(exc))

    if not host:
        raise RuntimeError("ONTAP_HOST is required (set ONTAP_HOST env var or store credentials in vault via ONTAP_SECRET_REF)")

    return host, username, password


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _adapter
    host, username, password = await _load_creds()

    _adapter = NetAppAdapter(
        adapter_id=ADAPTER_ID,
        host=host, username=username, password=password,
        nats_url=NATS_URL, nats_password=NATS_PASSWORD,
        mock_mode=MOCK_MODE,
    )

    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as client:
            await client.post("/api/v1/adapters", json={
                "id": ADAPTER_ID, "name": _adapter.name, "type": "netapp",
                "container_name": "netapp-adapter",
                "endpoint": f"http://netapp-adapter:{PORT}",
                "metrics_endpoint": f"http://netapp-adapter:{PORT}/metrics",
                "reconcile_interval_seconds": 300,
            })
    except Exception as exc:
        logger.warning("netapp.register_failed", error=str(exc))

    await _adapter.startup()
    logger.info("netapp_adapter.ready", adapter_id=ADAPTER_ID)

    adapter_app = _adapter.create_app()
    app.mount("/", adapter_app)

    yield
    await _adapter.shutdown()


app = FastAPI(title="Zenith NetApp Adapter", lifespan=lifespan, docs_url=None)
