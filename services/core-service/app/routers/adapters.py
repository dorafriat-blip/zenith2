from __future__ import annotations

import asyncio
import json
import os
import uuid

import httpx
import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..services import adapter_service, audit_service
from ..services.container_launcher import (
    launch_adapter_container, container_status,
    stop_container, restart_container, start_stopped_container, remove_container,
    container_logs,
)
from ..services.connectivity_test import test_connection

logger = structlog.get_logger()

router = APIRouter(prefix="/adapters", tags=["adapters"])

VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")


def _secret_name(adapter_id: str) -> str:
    return f"adapter/{adapter_id}/credentials"


async def _store_credentials(adapter_id: str, credentials: dict) -> str | None:
    """POST credentials JSON to vault. Returns secret ref name on success."""
    if not credentials:
        return None
    name = _secret_name(adapter_id)
    body = {"name": name, "value": json.dumps(credentials), "created_by": "core-service"}
    try:
        async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=10.0) as c:
            # Best-effort: delete prior version so create succeeds idempotently
            await c.delete(f"/secrets/{name}")
            r = await c.post("/secrets", json=body)
            r.raise_for_status()
        return name
    except Exception as exc:
        logger.warning("adapter.store_credentials_failed", adapter_id=adapter_id, error=str(exc))
        return None


async def _fetch_credentials(secret_ref: str | None) -> dict:
    if not secret_ref:
        return {}
    try:
        async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=10.0) as c:
            r = await c.get(f"/secrets/{secret_ref}/value")
            r.raise_for_status()
            payload = r.json().get("value", "")
        return json.loads(payload) if payload else {}
    except Exception as exc:
        logger.warning("adapter.fetch_credentials_failed", ref=secret_ref, error=str(exc))
        return {}


async def _delete_credentials(secret_ref: str | None) -> None:
    if not secret_ref:
        return
    try:
        async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=10.0) as c:
            await c.delete(f"/secrets/{secret_ref}")
    except Exception:
        pass


class AdapterCreate(BaseModel):
    id: str | None = None
    name: str
    type: str
    container_name: str
    endpoint: str
    metrics_endpoint: str
    reconcile_interval_seconds: int = 300
    config_secret_ref: str | None = None
    credentials: dict = {}


class AdapterStateUpdate(BaseModel):
    state: str | None = None
    health_score: float | None = None
    last_error: str | None = None
    error_count: int | None = None
    circuit_breaker_state: str | None = None


def _row(a) -> dict:
    return {
        "id": str(a.id),
        "name": a.name,
        "type": a.type,
        "state": a.state,
        "container_name": a.container_name,
        "endpoint": a.endpoint,
        "metrics_endpoint": a.metrics_endpoint,
        "health_score": a.health_score,
        "error_count": a.error_count,
        "last_error": a.last_error,
        "circuit_breaker_state": a.circuit_breaker_state,
        "reconcile_interval_seconds": a.reconcile_interval_seconds,
        "last_reconcile_at": a.last_reconcile_at.isoformat() if a.last_reconcile_at else None,
        "config_secret_ref": a.config_secret_ref,
        "created_at": a.created_at.isoformat(),
    }


@router.get("")
async def list_adapters(db: AsyncSession = Depends(get_db)) -> list[dict]:
    adapters = await adapter_service.list_adapters(db)
    return [_row(a) for a in adapters]


@router.post("/reconcile")
async def reconcile_adapters(types: str | None = None, db: AsyncSession = Depends(get_db)) -> dict:
    """On-demand reconcile across all (or filtered) adapters. Returns per-adapter status.

    `types` — optional comma-separated filter (e.g. "veeam,netapp,k10,commvault").
    """
    type_filter = set(t.strip() for t in types.split(",")) if types else None
    adapters = await adapter_service.list_adapters(db)
    targets = [a for a in adapters if (not type_filter or a.type in type_filter) and a.state in ("active", "degraded")]

    results: list[dict] = []
    async with httpx.AsyncClient(timeout=60.0) as client:
        tasks = [client.post(f"{a.endpoint}/reconcile") for a in targets]
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        for adapter, resp in zip(targets, responses):
            if isinstance(resp, Exception):
                results.append({"id": str(adapter.id), "name": adapter.name, "status": "error", "error": str(resp)})
            elif resp.is_success:
                results.append({"id": str(adapter.id), "name": adapter.name, "status": "ok"})
            else:
                results.append({"id": str(adapter.id), "name": adapter.name, "status": "error", "error": f"HTTP {resp.status_code}"})
    return {"triggered": len(targets), "results": results}


class ConnectivityTestRequest(BaseModel):
    type: str
    credentials: dict = {}


@router.post("/test-connection")
async def test_adapter_connection(body: ConnectivityTestRequest) -> dict:
    result = await test_connection(body.type, body.credentials)
    return {"ok": result.ok, "message": result.message, "detail": result.detail}


@router.post("", status_code=201)
async def register_adapter(body: AdapterCreate, db: AsyncSession = Depends(get_db)) -> dict:
    data = body.model_dump()
    credentials = data.pop("credentials", {})
    adapter = await adapter_service.register_adapter(db, data)

    # Persist credentials to vault so future start/restart can recover them
    secret_ref = await _store_credentials(str(adapter.id), credentials)
    if secret_ref:
        await adapter_service.update_adapter_state(db, adapter.id, config_secret_ref=secret_ref)
        adapter.config_secret_ref = secret_ref

    await audit_service.write(
        db, actor_id=None, actor_type="user",
        action="adapter.register", resource_type="adapter",
        resource_id=str(adapter.id),
        details={"name": adapter.name, "type": adapter.type},
    )

    # Fire-and-forget container start — don't block the response
    asyncio.create_task(launch_adapter_container(
        adapter_id=str(adapter.id),
        adapter_type=adapter.type,
        container_name=adapter.container_name,
        credentials=credentials,
        config_secret_ref=adapter.config_secret_ref,
    ))

    return _row(adapter)


@router.get("/{adapter_id}")
async def get_adapter(adapter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    return _row(a)


@router.patch("/{adapter_id}/state")
async def update_state(
    adapter_id: uuid.UUID,
    body: AdapterStateUpdate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    a = await adapter_service.update_adapter_state(db, adapter_id, **body.model_dump())
    if not a:
        raise HTTPException(404, "Adapter not found")
    return _row(a)


@router.delete("/{adapter_id}", status_code=204)
async def delete_adapter(adapter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> None:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    remove_container(a.container_name)
    await _delete_credentials(a.config_secret_ref)
    deleted = await adapter_service.delete_adapter(db, adapter_id)
    if not deleted:
        raise HTTPException(404, "Adapter not found")


@router.post("/{adapter_id}/start")
async def start_adapter(adapter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    status = container_status(a.container_name)
    if status == "running":
        return {"status": "already_running", "container": a.container_name}
    if status in ("exited", "created", "paused"):
        ok = start_stopped_container(a.container_name)
        if ok:
            await adapter_service.update_adapter_state(db, adapter_id, state="connecting")
            return {"status": "started", "container": a.container_name}
    # Container doesn't exist — relaunch (fetch credentials from vault first)
    credentials = await _fetch_credentials(a.config_secret_ref)
    asyncio.create_task(launch_adapter_container(
        adapter_id=str(a.id),
        adapter_type=a.type,
        container_name=a.container_name,
        credentials=credentials,
        config_secret_ref=a.config_secret_ref,
    ))
    await adapter_service.update_adapter_state(db, adapter_id, state="connecting")
    return {"status": "launching", "container": a.container_name}


@router.post("/{adapter_id}/stop")
async def stop_adapter(adapter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    stop_container(a.container_name)
    await adapter_service.update_adapter_state(db, adapter_id, state="disconnected")
    return {"status": "stopped", "container": a.container_name}


@router.post("/{adapter_id}/restart")
async def restart_adapter(adapter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    status = container_status(a.container_name)
    if status in ("running", "exited", "created"):
        restart_container(a.container_name)
    else:
        # Not found — relaunch (fetch credentials from vault first)
        credentials = await _fetch_credentials(a.config_secret_ref)
        asyncio.create_task(launch_adapter_container(
            adapter_id=str(a.id),
            adapter_type=a.type,
            container_name=a.container_name,
            credentials=credentials,
            config_secret_ref=a.config_secret_ref,
        ))
    await adapter_service.update_adapter_state(db, adapter_id, state="connecting")
    return {"status": "restarting", "container": a.container_name}


@router.get("/{adapter_id}/container-status")
async def get_container_status(adapter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    return {"container": a.container_name, "docker_status": container_status(a.container_name)}


@router.get("/{adapter_id}/logs")
async def get_adapter_logs(adapter_id: uuid.UUID, tail: int = 150, db: AsyncSession = Depends(get_db)) -> dict:
    a = await adapter_service.get_adapter(db, adapter_id)
    if not a:
        raise HTTPException(404, "Adapter not found")
    logs = container_logs(a.container_name, tail=tail)
    return {
        "container": a.container_name,
        "docker_status": container_status(a.container_name),
        "last_error": a.last_error,
        "error_count": a.error_count,
        "logs": logs,
    }
