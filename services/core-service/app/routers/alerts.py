"""
Alert generation from entity/adapter state.
Alerts are computed on-demand from DB state — no separate alert store.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.entity import Entity
from ..models.adapter import Adapter

router = APIRouter(prefix="/alerts", tags=["alerts"])

SEVERITY = {
    "error": "critical",
    "failed": "critical",
    "degraded": "warning",
    "maintenance": "info",
    "inactive": "info",
}


@router.get("")
async def list_alerts(db: AsyncSession = Depends(get_db)) -> list[dict]:
    alerts = []

    # Adapter alerts
    result = await db.execute(select(Adapter))
    for a in result.scalars().all():
        if a.state in ("failed", "degraded"):
            alerts.append({
                "id": f"adapter-{a.id}",
                "severity": SEVERITY.get(a.state, "warning"),
                "source": "adapter",
                "source_id": str(a.id),
                "title": f"Adapter {a.state.upper()}: {a.name}",
                "message": a.last_error or f"Adapter is in {a.state} state",
                "type": a.type,
            })
        if a.circuit_breaker_state == "open":
            alerts.append({
                "id": f"cb-{a.id}",
                "severity": "warning",
                "source": "circuit_breaker",
                "source_id": str(a.id),
                "title": f"Circuit Breaker OPEN: {a.name}",
                "message": "Adapter circuit breaker is open — calls are being blocked",
                "type": a.type,
            })

    # Entity error alerts (sample up to 20)
    result = await db.execute(
        select(Entity)
        .where(Entity.status == "error")
        .limit(20)
    )
    for e in result.scalars().all():
        alerts.append({
            "id": f"entity-{e.id}",
            "severity": "critical",
            "source": "entity",
            "source_id": str(e.id),
            "title": f"Entity ERROR: {e.name}",
            "message": f"{e.type.replace('_', ' ').title()} is in error state",
            "type": e.type,
        })

    return alerts


@router.get("/summary")
async def alert_summary(db: AsyncSession = Depends(get_db)) -> dict:
    alerts = await list_alerts(db)
    critical = sum(1 for a in alerts if a["severity"] == "critical")
    warning = sum(1 for a in alerts if a["severity"] == "warning")
    return {
        "total": len(alerts),
        "critical": critical,
        "warning": warning,
        "info": len(alerts) - critical - warning,
    }
