from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from .config import settings
from .database import engine
from .models import Base
from .routers import inventory, adapters, operations, alerts, audit
from .services.event_consumer import start_consumer, stop_consumer
from .services.reconcile_service import start_reconciler, stop_reconciler
from .services import entity_service
from .services.event_consumer import _build_edges
from .database import SessionLocal

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables (Alembic manages migrations in prod; this covers first-run)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await start_consumer()
    await start_reconciler()
    logger.info("core_service.startup")

    # Backfill graph nodes + edges for all existing entities on startup
    import asyncio
    asyncio.create_task(_backfill_graph())

    yield
    await stop_reconciler()
    await stop_consumer()
    await engine.dispose()
    logger.info("core_service.shutdown")


async def _backfill_graph() -> None:
    """On startup, send all existing entities to graph-service and rebuild edges."""
    import asyncio
    from sqlalchemy import select
    from .models.entity import Entity
    from .services.graph_trigger import trigger_graph_update

    await asyncio.sleep(3)  # let graph-service finish startup
    try:
        async with SessionLocal() as db:
            result = await db.execute(select(Entity))
            entities = result.scalars().all()

        logger.info("core_service.graph_backfill_start", count=len(entities))
        for e in entities:
            all_tags = list({*(e.tags or []), *(e.user_tags or [])})
            await trigger_graph_update(
                e.id, e.type, "entity.updated",
                name=e.name, status=e.status,
                adapter_id=str(e.source_adapter_id), tags=all_tags,
            )
            async with SessionLocal() as db:
                await _build_edges(db, e)

        logger.info("core_service.graph_backfill_done", count=len(entities))
    except Exception as exc:
        logger.warning("core_service.graph_backfill_failed", error=str(exc))


app = FastAPI(title="Zenith Core Service", lifespan=lifespan, docs_url=None)

app.include_router(inventory.router, prefix="/api/v1")
app.include_router(adapters.router, prefix="/api/v1")
app.include_router(operations.router, prefix="/api/v1")
app.include_router(alerts.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "core-service"}
