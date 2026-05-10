"""
Notify graph-service of entity changes via HTTP.
Graph-service maintains its own NetworkX in-memory graph.
"""
from __future__ import annotations

import uuid
import httpx
import structlog

from ..config import settings

logger = structlog.get_logger()
_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(base_url=settings.graph_service_url, timeout=10.0)
    return _client


async def trigger_graph_update(
    entity_id: uuid.UUID,
    entity_type: str,
    event_type: str,
    name: str | None = None,
    status: str | None = None,
    adapter_id: str | None = None,
    tags: list | None = None,
) -> None:
    try:
        client = get_client()
        await client.post("/internal/graph/update", json={
            "entity_id": str(entity_id),
            "entity_type": entity_type,
            "event_type": event_type,
            "name": name,
            "status": status,
            "adapter_id": adapter_id,
            "tags": tags or [],
        })
    except Exception as exc:
        logger.warning("graph_trigger.failed", entity_id=str(entity_id), error=str(exc))


async def trigger_graph_edge(
    source_id: uuid.UUID,
    target_id: uuid.UUID,
    edge_type: str,
    weight: float = 1.0,
) -> None:
    try:
        client = get_client()
        await client.post("/internal/graph/edge", json={
            "source_id": str(source_id),
            "target_id": str(target_id),
            "edge_type": edge_type,
            "weight": weight,
        })
    except Exception as exc:
        logger.warning("graph_trigger.edge_failed", source=str(source_id), target=str(target_id), error=str(exc))
