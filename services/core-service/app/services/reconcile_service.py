"""
Reconciliation scheduler.
Periodically checks each adapter's reconcile_interval and triggers a reconcile
by calling the adapter's /reconcile endpoint.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import structlog
from sqlalchemy import select

from ..database import SessionLocal
from ..models.adapter import Adapter

logger = structlog.get_logger()

_task: asyncio.Task | None = None


async def start_reconciler() -> None:
    global _task
    _task = asyncio.create_task(_reconcile_loop(), name="reconcile-scheduler")
    logger.info("reconcile_service.started")


async def stop_reconciler() -> None:
    if _task:
        _task.cancel()


async def _reconcile_loop() -> None:
    while True:
        try:
            await _check_adapters()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("reconcile_service.loop_error")
        await asyncio.sleep(30)


async def _check_adapters() -> None:
    now = datetime.now(timezone.utc)
    async with SessionLocal() as db:
        result = await db.execute(
            select(Adapter).where(Adapter.state.in_(["active", "degraded"]))
        )
        adapters = result.scalars().all()

    for adapter in adapters:
        last = adapter.last_reconcile_at or datetime(2000, 1, 1, tzinfo=timezone.utc)
        due = last + timedelta(seconds=adapter.reconcile_interval_seconds)
        if now >= due:
            asyncio.create_task(_trigger_reconcile(adapter))


async def _trigger_reconcile(adapter: Adapter) -> None:
    try:
        async with httpx.AsyncClient(base_url=adapter.endpoint, timeout=10.0) as client:
            await client.post("/reconcile")
        logger.debug("reconcile_service.triggered", adapter=adapter.name)
    except Exception as exc:
        logger.warning("reconcile_service.trigger_failed", adapter=adapter.name, error=str(exc))
