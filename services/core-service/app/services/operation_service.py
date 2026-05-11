"""
Day-2 operation dispatch.
Stores operation record, dispatches to adapter via NATS, tracks completion.
Idempotency key prevents double-execution on retry.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.operation import Operation
from ..models.adapter import Adapter
from . import audit_service

logger = structlog.get_logger()


async def submit_operation(db: AsyncSession, op_data: dict) -> Operation:
    idem_key = op_data.get("idempotency_key") or str(uuid.uuid4())

    # Idempotency check
    existing = await db.execute(
        select(Operation).where(Operation.idempotency_key == idem_key)
    )
    existing = existing.scalar_one_or_none()
    if existing:
        logger.info("operation_service.idempotent_hit", idempotency_key=idem_key)
        return existing

    op = Operation(
        id=uuid.UUID(str(op_data.get("id", uuid.uuid4()))),
        type=op_data["type"],
        target_entity_id=uuid.UUID(str(op_data["target_entity_id"])),
        target_adapter_id=uuid.UUID(str(op_data["target_adapter_id"])),
        parameters=op_data.get("parameters", {}),
        requested_by=uuid.UUID(str(op_data["requested_by"])),
        reason=op_data.get("reason"),
        idempotency_key=idem_key,
        status="pending",
    )
    db.add(op)
    await db.commit()
    await db.refresh(op)

    await audit_service.write(
        db,
        actor_id=op.requested_by,
        actor_type="user",
        action=op.type,
        resource_type="operation",
        resource_id=str(op.id),
        outcome="success",
        details={"target_entity_id": str(op.target_entity_id), "parameters": op.parameters},
    )

    # Dispatch to adapter
    await _dispatch_to_adapter(db, op)
    return op


async def _dispatch_to_adapter(db: AsyncSession, op: Operation) -> None:
    result = await db.execute(select(Adapter).where(Adapter.id == op.target_adapter_id))
    adapter = result.scalar_one_or_none()
    if not adapter:
        await _fail_operation(db, op, f"Adapter {op.target_adapter_id} not found")
        return

    if adapter.state not in ("active", "degraded"):
        await _fail_operation(db, op, f"Adapter state: {adapter.state}")
        return

    try:
        async with httpx.AsyncClient(base_url=adapter.endpoint, timeout=600.0) as client:
            resp = await client.post("/operations", json={
                "id": str(op.id),
                "type": op.type,
                "target_entity_id": str(op.target_entity_id),
                "target_adapter_id": str(op.target_adapter_id),
                "parameters": op.parameters,
                "requested_by": str(op.requested_by),
                "idempotency_key": op.idempotency_key,
            })
            if not resp.is_success:
                # Extract meaningful error from adapter response body
                try:
                    body = resp.json()
                    detail = body.get("detail") or body.get("message") or str(body)
                except Exception:
                    detail = resp.text[:500] or f"HTTP {resp.status_code}"
                await _fail_operation(db, op, f"Adapter error ({resp.status_code}): {detail}")
                return
            result_data = resp.json()

        op.status = result_data.get("status", "completed")
        op.result = result_data.get("result")
        op.error_message = result_data.get("error_message")
        op.completed_at = datetime.now(timezone.utc)
        op.duration_ms = result_data.get("duration_ms")
        await db.commit()
        logger.info("operation_service.dispatched", op_id=str(op.id), status=op.status)

    except httpx.TimeoutException:
        await _fail_operation(db, op, "Operation timed out — adapter did not respond within 600s")
    except Exception as exc:
        await _fail_operation(db, op, str(exc))


async def _fail_operation(db: AsyncSession, op: Operation, reason: str) -> None:
    op.status = "failed"
    op.error_message = reason
    op.completed_at = datetime.now(timezone.utc)
    await db.commit()
    logger.error("operation_service.failed", op_id=str(op.id), reason=reason)


async def get_operation(db: AsyncSession, op_id: uuid.UUID) -> Operation | None:
    result = await db.execute(select(Operation).where(Operation.id == op_id))
    return result.scalar_one_or_none()


async def list_operations(
    db: AsyncSession,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Operation]:
    q = select(Operation)
    if status:
        q = q.where(Operation.status == status)
    q = q.order_by(Operation.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    return result.scalars().all()
