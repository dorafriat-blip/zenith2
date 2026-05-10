"""
Reports adapter state back to core-service after connect/reconcile.
Every adapter should call these after each reconcile cycle.
"""
from __future__ import annotations

import os
import httpx
import structlog

logger = structlog.get_logger()

CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")


async def report_active(adapter_id: str, health_score: float = 1.0) -> None:
    await _patch(adapter_id, {"state": "active", "health_score": health_score, "error_count": 0, "last_error": None})


async def report_degraded(adapter_id: str, error: str) -> None:
    await _patch(adapter_id, {"state": "degraded", "health_score": 0.4, "last_error": str(error)})


async def report_failed(adapter_id: str, error: str) -> None:
    await _patch(adapter_id, {"state": "failed", "health_score": 0.0, "last_error": str(error)})


async def report_connecting(adapter_id: str) -> None:
    await _patch(adapter_id, {"state": "connecting", "health_score": 0.0})


async def _patch(adapter_id: str, payload: dict) -> None:
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=5.0) as client:
            await client.patch(f"/api/v1/adapters/{adapter_id}/state", json=payload)
    except Exception as exc:
        logger.warning("state_reporter.failed", adapter_id=adapter_id, error=str(exc))
