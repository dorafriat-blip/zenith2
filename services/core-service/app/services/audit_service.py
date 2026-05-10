"""
Write audit log entries. Fire-and-forget — never raises.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.audit import AuditLog

logger = structlog.get_logger()


async def write(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | str | None,
    actor_type: str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    outcome: str = "success",
    details: dict | None = None,
    ip_address: str | None = None,
) -> None:
    try:
        entry = AuditLog(
            id=uuid.uuid4(),
            timestamp=datetime.now(timezone.utc),
            actor_id=uuid.UUID(str(actor_id)) if actor_id else None,
            actor_type=actor_type,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            outcome=outcome,
            details=details or {},
            ip_address=ip_address,
        )
        db.add(entry)
        await db.commit()
    except Exception as exc:
        logger.warning("audit_service.write_failed", error=str(exc))
