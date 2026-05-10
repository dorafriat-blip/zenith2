from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..services import operation_service

router = APIRouter(prefix="/operations", tags=["operations"])


class OperationSubmit(BaseModel):
    type: str
    target_entity_id: uuid.UUID
    target_adapter_id: uuid.UUID
    parameters: dict = {}
    requested_by: uuid.UUID
    reason: str | None = None
    idempotency_key: str | None = None


def _row(op) -> dict:
    return {
        "id": str(op.id),
        "type": op.type,
        "target_entity_id": str(op.target_entity_id),
        "target_adapter_id": str(op.target_adapter_id),
        "parameters": op.parameters,
        "requested_by": str(op.requested_by),
        "reason": op.reason,
        "idempotency_key": op.idempotency_key,
        "status": op.status,
        "result": op.result,
        "error_message": op.error_message,
        "retry_count": op.retry_count,
        "started_at": op.started_at.isoformat() if op.started_at else None,
        "completed_at": op.completed_at.isoformat() if op.completed_at else None,
        "duration_ms": op.duration_ms,
        "created_at": op.created_at.isoformat(),
    }


@router.post("", status_code=202)
async def submit_operation(body: OperationSubmit, db: AsyncSession = Depends(get_db)) -> dict:
    op = await operation_service.submit_operation(db, body.model_dump())
    return _row(op)


@router.get("")
async def list_operations(
    status: str | None = None,
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    ops = await operation_service.list_operations(db, status=status, limit=limit, offset=offset)
    return [_row(op) for op in ops]


@router.get("/{op_id}")
async def get_operation(op_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    op = await operation_service.get_operation(db, op_id)
    if not op:
        raise HTTPException(404, "Operation not found")
    return _row(op)
