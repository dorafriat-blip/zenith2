from __future__ import annotations

import asyncio
import uuid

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

router = APIRouter(prefix="/adapters", tags=["adapters"])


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
    # Container doesn't exist — relaunch (credentials already in vault)
    asyncio.create_task(launch_adapter_container(
        adapter_id=str(a.id),
        adapter_type=a.type,
        container_name=a.container_name,
        credentials={},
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
        # Not found — relaunch
        asyncio.create_task(launch_adapter_container(
            adapter_id=str(a.id),
            adapter_type=a.type,
            container_name=a.container_name,
            credentials={},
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
