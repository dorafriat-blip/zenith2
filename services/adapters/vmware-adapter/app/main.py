from __future__ import annotations

import os
from contextlib import asynccontextmanager

import httpx
import structlog
import uvicorn

from .vmware_adapter import VMwareAdapter

logger = structlog.get_logger()

ADAPTER_ID = os.environ["ADAPTER_ID"]
NATS_URL = os.environ.get("NATS_URL", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD")
VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")
PORT = int(os.environ.get("PORT", "8081"))
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9091"))

_adapter: VMwareAdapter | None = None


async def _load_credentials() -> tuple[str, int, str, str]:
    import json as _json

    # Direct env vars override everything (dev shortcut)
    host = os.environ.get("VCENTER_HOST", "")
    port = int(os.environ.get("VCENTER_PORT", "443"))
    username = os.environ.get("VCENTER_USERNAME", "")
    password = os.environ.get("VCENTER_PASSWORD", "")

    if host and username and password:
        return host, port, username, password

    # Auto-discover: adapter record → config_secret_ref → vault
    secret_ref = os.environ.get("VCENTER_SECRET_REF", "")

    if not secret_ref:
        try:
            async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as client:
                resp = await client.get(f"/api/v1/adapters/{ADAPTER_ID}")
                if resp.status_code == 200:
                    secret_ref = resp.json().get("config_secret_ref", "")
                    logger.info("vmware.discovered_secret_ref", ref=secret_ref)
        except Exception as exc:
            logger.warning("vmware.core_lookup_failed", error=str(exc))

    if secret_ref:
        try:
            async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=10.0) as client:
                resp = await client.get(f"/secrets/{secret_ref}/value")
                if resp.status_code == 200:
                    creds = _json.loads(resp.json()["value"])
                    host = creds.get("host", host)
                    port = int(creds.get("port", port))
                    username = creds.get("username", username)
                    password = creds.get("password", password)
                else:
                    logger.warning("vmware.vault_fetch_failed", status=resp.status_code, ref=secret_ref)
        except Exception as exc:
            logger.warning("vmware.vault_fetch_failed", error=str(exc))

    if not host:
        raise RuntimeError(f"No vCenter credentials found. Register adapter via UI or set VCENTER_HOST/USERNAME/PASSWORD env vars.")
    if not username or not password:
        raise RuntimeError("VCENTER_USERNAME and VCENTER_PASSWORD are required")

    return host, port, username, password


@asynccontextmanager
async def lifespan(app):
    global _adapter
    host, port, username, password = await _load_credentials()

    _adapter = VMwareAdapter(
        adapter_id=ADAPTER_ID,
        host=host,
        port=port,
        username=username,
        password=password,
        nats_url=NATS_URL,
        nats_password=NATS_PASSWORD,
    )

    # Register with core-service
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=10.0) as client:
            await client.post("/api/v1/adapters", json={
                "id": ADAPTER_ID,
                "name": _adapter.name,
                "type": "vmware",
                "container_name": f"vmware-adapter",
                "endpoint": f"http://vmware-adapter:{PORT}",
                "metrics_endpoint": f"http://vmware-adapter:{PORT}/metrics",
            })
    except Exception as exc:
        logger.warning("vmware.register_failed", error=str(exc))

    await _adapter.startup()
    logger.info("vmware_adapter.ready", adapter_id=ADAPTER_ID)

    yield

    await _adapter.shutdown()


from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse

app = FastAPI(title="Zenith VMware Adapter", lifespan=lifespan, docs_url=None)


@app.get("/health")
async def health() -> dict:
    if _adapter is None:
        return {"state": "starting"}
    return {
        "adapter": _adapter.name,
        "state": _adapter.state_machine.state.value,
        "circuit_breaker": _adapter.circuit_breaker.state.value,
    }


@app.get("/metrics")
async def metrics() -> Response:
    if _adapter is None:
        return Response(content="", media_type="text/plain")
    data, ct = _adapter.metrics.render()
    return Response(content=data, media_type=ct)


@app.post("/operations")
async def execute_op(request: dict) -> dict:
    from zenith_adapter_sdk import OperationRequest, OperationStatus, OperationResult
    if _adapter is None:
        return {"status": "failed", "error_message": "Adapter not ready"}
    op = OperationRequest(**request)
    result = await _adapter.execute_operation(op)
    return result.model_dump()


async def _ensure_connected():
    """Reconnect vCenter session if expired."""
    import asyncio
    lp = asyncio.get_event_loop()
    try:
        await lp.run_in_executor(None, _adapter._vcenter.get_content)
    except Exception:
        await lp.run_in_executor(None, _adapter._vcenter.connect)


@app.get("/templates")
async def list_templates():
    import asyncio
    if _adapter is None:
        return []
    lp = asyncio.get_event_loop()
    await _ensure_connected()
    templates = await lp.run_in_executor(None, _adapter._vcenter.get_all_templates)
    result = []
    for t in templates:
        try:
            cfg = t.config
            result.append({
                "moref": t._moId,
                "name": cfg.name if cfg else t._moId,
                "guest_os": cfg.guestFullName if cfg else "",
                "cpu_count": cfg.hardware.numCPU if cfg and cfg.hardware else 0,
                "memory_mb": cfg.hardware.memoryMB if cfg and cfg.hardware else 0,
            })
        except Exception:
            pass
    return sorted(result, key=lambda x: x["name"])


@app.get("/resource-pools")
async def list_resource_pools():
    import asyncio
    if _adapter is None:
        return []
    lp = asyncio.get_event_loop()
    await _ensure_connected()
    pools = await lp.run_in_executor(None, _adapter._vcenter.get_all_resource_pools)
    result = []
    for p in pools:
        try:
            result.append({"moref": p._moId, "name": p.name, "parent": getattr(p.parent, "name", "")})
        except Exception:
            pass
    return result


@app.get("/datastores")
async def list_datastores_detail():
    import asyncio
    if _adapter is None:
        return []
    lp = asyncio.get_event_loop()
    await _ensure_connected()
    dss = await lp.run_in_executor(None, _adapter._vcenter.get_all_datastores)
    result = []
    for ds in dss:
        try:
            s = ds.summary
            result.append({
                "moref": ds._moId,
                "name": s.name if s else ds._moId,
                "capacity_gb": round(s.capacity / 1024**3, 1) if s and s.capacity else 0,
                "free_gb": round(s.freeSpace / 1024**3, 1) if s and s.freeSpace else 0,
                "type": s.type if s else "",
            })
        except Exception:
            pass
    return sorted(result, key=lambda x: x["name"])


@app.get("/folders")
async def list_folders():
    import asyncio
    if _adapter is None:
        return []
    lp = asyncio.get_event_loop()
    await _ensure_connected()
    folders = await lp.run_in_executor(None, _adapter._vcenter.get_all_vm_folders)
    result = []
    for f in folders:
        try:
            result.append({"moref": f._moId, "name": f.name, "parent": getattr(f.parent, "name", "")})
        except Exception:
            pass
    return result


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=PORT, reload=False)
