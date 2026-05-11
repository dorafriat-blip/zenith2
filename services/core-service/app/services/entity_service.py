"""
Entity CRUD + upsert logic.
Upsert by (source_adapter_id, external_id) — canonical merge strategy.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import structlog
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.entity import Entity

logger = structlog.get_logger()


async def upsert_entity(db: AsyncSession, data: dict[str, Any]) -> Entity:
    """
    Insert or update entity by (source_adapter_id, external_id).
    Returns the persisted Entity row.
    """
    now = datetime.now(timezone.utc)
    adapter_id = uuid.UUID(str(data["source_adapter_id"]))
    external_id = data["external_id"]

    stmt = (
        pg_insert(Entity)
        .values(
            id=data.get("id", uuid.uuid4()),
            type=data["type"],
            external_id=external_id,
            source_adapter_id=adapter_id,
            name=data["name"],
            status=data.get("status", "unknown"),
            desired_state=data.get("desired_state"),
            metadata_=data.get("metadata", {}),
            tags=data.get("tags", []),
            type_data=_extract_type_data(data),
            last_seen_at=now,
            created_at=now,
            updated_at=now,
        )
        .on_conflict_do_update(
            index_elements=["source_adapter_id", "external_id"],
            set_={
                "type": data["type"],
                "name": data["name"],
                "status": data.get("status", "unknown"),
                "desired_state": data.get("desired_state"),
                "metadata": data.get("metadata", {}),
                "tags": data.get("tags", []),
                "type_data": _extract_type_data(data),
                "last_seen_at": now,
                "updated_at": now,
            },
        )
        .returning(Entity)
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.scalar_one()


async def get_entity(db: AsyncSession, entity_id: uuid.UUID) -> Entity | None:
    result = await db.execute(select(Entity).where(Entity.id == entity_id))
    return result.scalar_one_or_none()


async def list_entities(
    db: AsyncSession,
    entity_type: str | None = None,
    adapter_id: uuid.UUID | None = None,
    status: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[Entity]:
    q = select(Entity)
    if entity_type:
        q = q.where(Entity.type == entity_type)
    if adapter_id:
        q = q.where(Entity.source_adapter_id == adapter_id)
    if status:
        q = q.where(Entity.status == status)
    q = q.limit(limit).offset(offset).order_by(Entity.name)
    result = await db.execute(q)
    return result.scalars().all()


async def delete_entity(db: AsyncSession, adapter_id: uuid.UUID, external_id: str) -> int:
    result = await db.execute(
        delete(Entity).where(
            Entity.source_adapter_id == adapter_id,
            Entity.external_id == external_id,
        )
    )
    await db.commit()
    return result.rowcount


async def find_entity_by_name(db: AsyncSession, name: str, adapter_id: uuid.UUID) -> Entity | None:
    result = await db.execute(
        select(Entity).where(
            Entity.name == name,
            Entity.source_adapter_id == adapter_id,
        ).limit(1)
    )
    return result.scalar_one_or_none()


def _extract_type_data(data: dict[str, Any]) -> dict[str, Any]:
    """Strip base fields, keep type-specific fields in type_data column."""
    base_fields = {
        "id", "type", "external_id", "source_adapter_id", "name",
        "status", "desired_state", "metadata", "tags",
        "created_at", "updated_at", "last_seen_at",
    }
    return {k: v for k, v in data.items() if k not in base_fields}
