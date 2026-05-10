"""
PostgreSQL-backed graph node/edge persistence.
NetworkX in-memory graph rebuilt from here on startup.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, Float, String, DateTime, select, delete
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
import os

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def _now():
    return datetime.now(timezone.utc)


class GraphNodeRow(Base):
    __tablename__ = "graph_nodes"
    id = Column(UUID(as_uuid=True), primary_key=True)
    node_type = Column(String(64), nullable=False)
    name = Column(String(512), nullable=False)
    status = Column(String(32), nullable=False, default="unknown")
    adapter_id = Column(UUID(as_uuid=True), nullable=False)
    properties = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=_now)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now)


class GraphEdgeRow(Base):
    __tablename__ = "graph_edges"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id = Column(UUID(as_uuid=True), nullable=False)
    target_id = Column(UUID(as_uuid=True), nullable=False)
    edge_type = Column(String(64), nullable=False)
    weight = Column(Float, nullable=False, default=1.0)
    properties = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=_now)
    updated_at = Column(DateTime(timezone=True), default=_now)


async def load_all_nodes(db: AsyncSession) -> list[GraphNodeRow]:
    result = await db.execute(select(GraphNodeRow))
    return result.scalars().all()


async def load_all_edges(db: AsyncSession) -> list[GraphEdgeRow]:
    result = await db.execute(select(GraphEdgeRow))
    return result.scalars().all()


async def upsert_node(db: AsyncSession, node_id: uuid.UUID, node_type: str, name: str,
                      status: str, adapter_id: uuid.UUID, properties: dict) -> None:
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    now = _now()
    stmt = (
        pg_insert(GraphNodeRow)
        .values(id=node_id, node_type=node_type, name=name, status=status,
                adapter_id=adapter_id, properties=properties,
                created_at=now, updated_at=now)
        .on_conflict_do_update(
            index_elements=["id"],
            set_={"node_type": node_type, "name": name, "status": status,
                  "properties": properties, "updated_at": now},
        )
    )
    await db.execute(stmt)
    await db.commit()


async def upsert_edge(db: AsyncSession, source_id: uuid.UUID, target_id: uuid.UUID,
                      edge_type: str, weight: float = 1.0, properties: dict | None = None) -> None:
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    now = _now()
    stmt = (
        pg_insert(GraphEdgeRow)
        .values(id=uuid.uuid4(), source_id=source_id, target_id=target_id,
                edge_type=edge_type, weight=weight, properties=properties or {},
                created_at=now, updated_at=now)
        .on_conflict_do_nothing()
    )
    await db.execute(stmt)
    await db.commit()


async def delete_node(db: AsyncSession, node_id: uuid.UUID) -> None:
    await db.execute(delete(GraphNodeRow).where(GraphNodeRow.id == node_id))
    await db.execute(
        delete(GraphEdgeRow).where(
            (GraphEdgeRow.source_id == node_id) | (GraphEdgeRow.target_id == node_id)
        )
    )
    await db.commit()
