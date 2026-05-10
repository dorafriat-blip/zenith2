from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
import structlog
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from . import graph_engine
from .graph_store import SessionLocal, Base, engine, load_all_nodes, load_all_edges, upsert_node, delete_node, upsert_edge

logger = structlog.get_logger()

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/2")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)
    graph_engine.set_redis(redis_client)

    async with SessionLocal() as db:
        nodes = await load_all_nodes(db)
        edges = await load_all_edges(db)
    graph_engine.load_from_db_data(nodes, edges)

    logger.info("graph_service.startup", nodes=len(nodes), edges=len(edges))
    yield
    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(title="Zenith Graph Service", lifespan=lifespan, docs_url=None)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "graph-service",
            "nodes": len(graph_engine.all_nodes()), "edges": len(graph_engine.all_edges())}


# ── Internal: called by core-service after entity changes ─────────────────────

class GraphUpdateEvent(BaseModel):
    entity_id: str
    entity_type: str
    event_type: str
    name: str | None = None
    status: str | None = None
    adapter_id: str | None = None
    tags: list = []


@app.post("/internal/graph/update", status_code=204)
async def internal_update(event: GraphUpdateEvent) -> None:
    if event.event_type == "entity.deleted":
        graph_engine.remove_node(event.entity_id)
        async with SessionLocal() as db:
            await delete_node(db, uuid.UUID(event.entity_id))
    else:
        graph_engine.upsert_node(
            event.entity_id,
            node_type=event.entity_type,
            name=event.name or event.entity_id,
            status=event.status or "unknown",
            adapter_id=event.adapter_id or "",
            tags=event.tags,
        )
        if event.adapter_id:
            async with SessionLocal() as db:
                await upsert_node(
                    db,
                    node_id=uuid.UUID(event.entity_id),
                    node_type=event.entity_type,
                    name=event.name or event.entity_id,
                    status=event.status or "unknown",
                    adapter_id=uuid.UUID(event.adapter_id),
                    properties={"tags": event.tags},
                )


# ── Public graph API ──────────────────────────────────────────────────────────

@app.get("/api/v1/graph/nodes")
async def list_nodes() -> list[dict]:
    return graph_engine.all_nodes()


@app.get("/api/v1/graph/topology")
async def topology() -> dict:
    return {"nodes": graph_engine.all_nodes(), "edges": graph_engine.all_edges()}


@app.get("/api/v1/graph/nodes/{node_id}")
async def get_node(node_id: str) -> dict:
    node = graph_engine.get_node(node_id)
    if not node:
        raise HTTPException(404, "Node not found")
    return node


@app.get("/api/v1/graph/nodes/{node_id}/blast-radius")
async def blast_radius(node_id: str, max_depth: int = 6) -> dict:
    return await graph_engine.blast_radius(node_id, max_depth=max_depth)


@app.get("/api/v1/graph/nodes/{node_id}/dependencies")
async def node_dependencies(node_id: str) -> list[dict]:
    return await graph_engine.dependencies(node_id)


@app.get("/api/v1/graph/nodes/{node_id}/dependents")
async def node_dependents(node_id: str) -> list[dict]:
    return await graph_engine.dependents(node_id)


class EdgeUpsertEvent(BaseModel):
    source_id: str
    target_id: str
    edge_type: str
    weight: float = 1.0
    properties: dict = {}


@app.post("/internal/graph/edge", status_code=204)
async def internal_edge(event: EdgeUpsertEvent) -> None:
    graph_engine.upsert_edge(event.source_id, event.target_id, event.edge_type, event.weight)
    async with SessionLocal() as db:
        import uuid as _uuid
        await upsert_edge(db,
            source_id=_uuid.UUID(event.source_id),
            target_id=_uuid.UUID(event.target_id),
            edge_type=event.edge_type,
            weight=event.weight,
            properties=event.properties,
        )


class SimulateRequest(BaseModel):
    node_id: str
    failure_type: str = "total"


@app.post("/api/v1/graph/simulate")
async def simulate(req: SimulateRequest) -> dict:
    return await graph_engine.blast_radius(req.node_id)
