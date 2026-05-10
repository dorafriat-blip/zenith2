from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.audit import AuditLog
from ..services import audit_service

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditWriteRequest(BaseModel):
    actor_id: str | None = None
    actor_type: str = "user"
    action: str
    resource_type: str
    resource_id: str | None = None
    outcome: str = "success"
    details: dict = {}
    ip_address: str | None = None


@router.post("/internal", status_code=204, include_in_schema=False)
async def write_audit(req: AuditWriteRequest, db: AsyncSession = Depends(get_db)) -> None:
    await audit_service.write(
        db,
        actor_id=req.actor_id,
        actor_type=req.actor_type,
        action=req.action,
        resource_type=req.resource_type,
        resource_id=req.resource_id,
        outcome=req.outcome,
        details=req.details,
        ip_address=req.ip_address,
    )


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
