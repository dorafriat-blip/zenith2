from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI

from .k8s_adapter import K8sAdapter

logger = structlog.get_logger()

ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8082"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9092"))

_adapter: K8sAdapter | None = None


async def _load_config() -> tuple[str | None, str | None, str | None]:
    secret_ref = os.environ.get("K8S_SECRET_REF", "")
    kubeconfig_path = os.environ.get("KUBECONFIG_PATH")
    api_server = os.environ.get("K8S_API_SERVER")
    token = None

    if secret_ref:
        try:
            async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=5.0) as client:
                resp = await client.get(f"/secrets/{secret_ref}/value")
                if resp.status_code == 200:
                    creds = json.loads(resp.json()["value"])
                    api_server = creds.get("api_server", api_server)
                    token = creds.get("token")
        except Exception as exc:
            logger.warning("k8s.vault_fetch_failed", error=str(exc))

    return kubeconfig_path, api_server, token


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _adapter
    kubeconfig_path, api_server, token = await _load_config()

    _adapter = K8sAdapter(
        adapter_id=ADAPTER_ID,
        kubeconfig_path=kubeconfig_path,
        api_server=api_server,
        token=token,
        nats_url=NATS_URL,
        nats_password=NATS_PASSWORD,
    )

    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as client:
            await client.post("/api/v1/adapters", json={
                "id": ADAPTER_ID,
                "name": _adapter.name,
                "type": "kubernetes",
                "container_name": "kubernetes-adapter",
                "endpoint": f"http://kubernetes-adapter:{PORT}",
                "metrics_endpoint": f"http://kubernetes-adapter:{METRICS_PORT}/metrics",
                "reconcile_interval_seconds": 120,
            })
    except Exception as exc:
        logger.warning("k8s.register_failed", error=str(exc))

    await _adapter.startup()
    logger.info("k8s_adapter.ready", adapter_id=ADAPTER_ID)

    adapter_app = _adapter.create_app()
    app.mount("/", adapter_app)

    yield
    await _adapter.shutdown()


app = FastAPI(title="Zenith Kubernetes Adapter", lifespan=lifespan, docs_url=None)
