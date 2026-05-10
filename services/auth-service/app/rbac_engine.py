"""
RBAC policy evaluation engine.
Evaluates: principal → resource → action → scope.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

import structlog

logger = structlog.get_logger()


@dataclass(frozen=True)
class AuthContext:
    user_id: uuid.UUID
    username: str
    groups: list[str]
    is_admin: bool = False


@dataclass(frozen=True)
class PermissionCheck:
    resource_type: str
    action: str
    scope_type: str = "global"
    scope_id: uuid.UUID | None = None


async def check_permission(
    ctx: AuthContext,
    check: PermissionCheck,
    db: AsyncSession,
) -> bool:
    if ctx.is_admin:
        return True

    from .models import RBACPolicy

    principal_ids = [ctx.user_id] + [_group_id(g) for g in ctx.groups]
    now = datetime.now(timezone.utc)

    result = await db.execute(
        select(RBACPolicy).where(
            RBACPolicy.principal_id.in_(principal_ids),
            RBACPolicy.resource_type == check.resource_type,
        )
    )
    policies = result.scalars().all()

    for policy in policies:
        if policy.expires_at and policy.expires_at < now:
            continue
        if check.action not in policy.actions:
            continue
        if not _scope_matches(policy, check):
            continue
        if not _conditions_pass(policy.conditions, ctx):
            continue
        logger.debug(
            "rbac.allowed",
            user=str(ctx.user_id),
            resource=check.resource_type,
            action=check.action,
            policy=str(policy.id),
        )
        return True

    logger.info(
        "rbac.denied",
        user=str(ctx.user_id),
        resource=check.resource_type,
        action=check.action,
    )
    return False


def _scope_matches(policy: Any, check: PermissionCheck) -> bool:
    if policy.scope_type == "global":
        return True
    if policy.scope_type == check.scope_type:
        if policy.scope_id is None or policy.scope_id == check.scope_id:
            return True
    return False


def _conditions_pass(conditions: dict, ctx: AuthContext) -> bool:
    if not conditions:
        return True
    # time-based condition example: {"time_range": {"start": "08:00", "end": "18:00"}}
    # tag-based conditions can be added here
    return True


def _group_id(group_name: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"group:{group_name}")
