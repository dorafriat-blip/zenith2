from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.audit import AuditLog

router = APIRouter(prefix="/audit", tags=["audit"])


def _row(a: AuditLog) -> dict:
    return {
        "id": str(a.id),
        "timestamp": a.timestamp.isoformat(),
        "actor_id": str(a.actor_id) if a.actor_id else None,
        "actor_type": a.actor_type,
        "action": a.action,
        "resource_type": a.resource_type,
        "resource_id": a.resource_id,
        "outcome": a.outcome,
        "details": a.details,
        "ip_address": a.ip_address,
    }


@router.get("")
async def list_audit_logs(
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    actor_type: str | None = None,
    resource_type: str | None = None,
    outcome: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> dict:
    q = select(AuditLog).order_by(desc(AuditLog.timestamp))
    if actor_type:
        q = q.where(AuditLog.actor_type == actor_type)
    if resource_type:
        q = q.where(AuditLog.resource_type == resource_type)
    if outcome:
        q = q.where(AuditLog.outcome == outcome)

    count_q = q.with_only_columns(AuditLog.id)
    total_result = await db.execute(count_q)
    total = len(total_result.all())

    result = await db.execute(q.offset(offset).limit(limit))
    items = [_row(a) for a in result.scalars().all()]
    return {"total": total, "items": items}
