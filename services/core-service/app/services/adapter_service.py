from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.adapter import Adapter

logger = structlog.get_logger()


async def register_adapter(db: AsyncSession, data: dict) -> Adapter:
    adapter = Adapter(
        id=uuid.UUID(str(data["id"])) if data.get("id") else uuid.uuid4(),
        name=data["name"],
        type=data["type"],
        container_name=data["container_name"],
        endpoint=data["endpoint"],
        metrics_endpoint=data["metrics_endpoint"],
        reconcile_interval_seconds=data.get("reconcile_interval_seconds", 300),
        config_secret_ref=data.get("config_secret_ref"),
    )
    db.add(adapter)
    await db.commit()
    await db.refresh(adapter)
    logger.info("adapter_service.registered", name=adapter.name, type=adapter.type)
    return adapter


async def update_adapter_state(
    db: AsyncSession,
    adapter_id: uuid.UUID,
    state: str | None = None,
    health_score: float | None = None,
    last_error: str | None = None,
    error_count: int | None = None,
    circuit_breaker_state: str | None = None,
    config_secret_ref: str | None = None,
) -> Adapter | None:
    result = await db.execute(select(Adapter).where(Adapter.id == adapter_id))
    adapter = result.scalar_one_or_none()
    if not adapter:
        return None

    if state is not None:
        adapter.state = state
    if health_score is not None:
        adapter.health_score = health_score
    if error_count is not None:
        adapter.error_count = error_count
    elif last_error is not None:
        adapter.error_count += 1
    adapter.last_error = last_error  # propagate always, including None to clear
    if circuit_breaker_state is not None:
        adapter.circuit_breaker_state = circuit_breaker_state
    if config_secret_ref is not None:
        adapter.config_secret_ref = config_secret_ref
    if state == "active":
        adapter.last_reconcile_at = datetime.now(timezone.utc)

    await db.commit()
    return adapter


async def get_adapter(db: AsyncSession, adapter_id: uuid.UUID) -> Adapter | None:
    result = await db.execute(select(Adapter).where(Adapter.id == adapter_id))
    return result.scalar_one_or_none()


async def list_adapters(db: AsyncSession) -> list[Adapter]:
    result = await db.execute(select(Adapter).order_by(Adapter.name))
    return result.scalars().all()


async def delete_adapter(db: AsyncSession, adapter_id: uuid.UUID) -> bool:
    result = await db.execute(select(Adapter).where(Adapter.id == adapter_id))
    adapter = result.scalar_one_or_none()
    if not adapter:
        return False
    await db.delete(adapter)
    await db.commit()
    return True
