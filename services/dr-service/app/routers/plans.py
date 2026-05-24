"""Failover Plan CRUD endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import FailoverPlan

router = APIRouter(prefix="/api/v1/dr/plans", tags=["dr-plans"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class PlanCreate(BaseModel):
    name: str
    description: str | None = None
    tag_filters: list | dict = []          # list (legacy) or single rule dict (dynamic plan)
    workload_ids: list[str] = []
    is_dynamic: bool = False
    resolved_workloads: list = []
    stages: list = []
    pre_scripts: list = []
    post_scripts: list = []
    desired_timestamp: str | None = None
    estimated_duration_seconds: int | None = None
    status: str | None = None


class PlanUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: str | None = None
    tag_filters: list | dict | None = None
    workload_ids: list | None = None
    is_dynamic: bool | None = None
    resolved_workloads: list | None = None
    stages: list | None = None
    pre_scripts: list | None = None
    post_scripts: list | None = None
    desired_timestamp: str | None = None
    estimated_duration_seconds: int | None = None


def _row(p: FailoverPlan) -> dict:
    return {
        "id": str(p.id),
        "name": p.name,
        "description": p.description,
        "status": p.status,
        "tag_filters": p.tag_filters,
        "workload_ids": p.workload_ids,
        "is_dynamic": p.is_dynamic,
        "resolved_workloads": p.resolved_workloads,
        "stages": p.stages,
        "pre_scripts": p.pre_scripts,
        "post_scripts": p.post_scripts,
        "desired_timestamp": p.desired_timestamp.isoformat() if p.desired_timestamp else None,
        "estimated_duration_seconds": p.estimated_duration_seconds,
        "last_executed_at": p.last_executed_at.isoformat() if p.last_executed_at else None,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
        "workload_count": len(p.resolved_workloads),
        "stage_count": len(p.stages),
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("")
async def list_plans(db: AsyncSession = Depends(get_db)) -> list[dict]:
    result = await db.execute(select(FailoverPlan).order_by(FailoverPlan.created_at.desc()))
    return [_row(p) for p in result.scalars().all()]


@router.post("", status_code=201)
async def create_plan(body: PlanCreate, db: AsyncSession = Depends(get_db)) -> dict:
    ts = None
    if body.desired_timestamp:
        try:
            ts = datetime.fromisoformat(body.desired_timestamp.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(400, f"Invalid desired_timestamp: {body.desired_timestamp}")

    plan = FailoverPlan(
        name=body.name,
        description=body.description,
        tag_filters=body.tag_filters,
        workload_ids=body.workload_ids,
        is_dynamic=body.is_dynamic,
        resolved_workloads=body.resolved_workloads,
        stages=body.stages,
        pre_scripts=body.pre_scripts,
        post_scripts=body.post_scripts,
        desired_timestamp=ts,
        estimated_duration_seconds=body.estimated_duration_seconds,
        status=body.status or ("ready" if body.stages else "draft"),
    )
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    return _row(plan)


@router.get("/{plan_id}")
async def get_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    p = await _get_or_404(db, plan_id)
    return _row(p)


@router.put("/{plan_id}")
async def update_plan(
    plan_id: uuid.UUID, body: PlanUpdate, db: AsyncSession = Depends(get_db)
) -> dict:
    p = await _get_or_404(db, plan_id)
    for field, val in body.model_dump(exclude_none=True).items():
        if field == "desired_timestamp" and isinstance(val, str):
            val = datetime.fromisoformat(val.replace("Z", "+00:00"))
        setattr(p, field, val)
    p.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(p)
    return _row(p)


@router.delete("/{plan_id}", status_code=204)
async def delete_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> None:
    p = await _get_or_404(db, plan_id)
    await db.delete(p)
    await db.commit()


async def _get_or_404(db: AsyncSession, plan_id: uuid.UUID) -> FailoverPlan:
    result = await db.execute(select(FailoverPlan).where(FailoverPlan.id == plan_id))
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(404, f"Plan {plan_id} not found")
    return p
