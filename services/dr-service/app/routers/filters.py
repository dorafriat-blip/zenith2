"""SavedFilter CRUD endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import SavedFilter

router = APIRouter(prefix="/api/v1/dr/filters", tags=["dr-filters"])


class FilterRuleBody(BaseModel):
    include_tags: list[str] = Field(default_factory=list)
    exclude_tags: list[str] = Field(default_factory=list)
    match_mode: str = "all"
    entity_types: list[str] = Field(default_factory=list)
    adapter_ids: list[str] = Field(default_factory=list)
    name_query: str = ""


class SavedFilterCreate(BaseModel):
    name: str
    description: str | None = None
    rule: FilterRuleBody


class SavedFilterUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    rule: FilterRuleBody | None = None


def _row(f: SavedFilter) -> dict:
    return {
        "id":          str(f.id),
        "name":        f.name,
        "description": f.description,
        "rule":        f.rule,
        "created_at":  f.created_at.isoformat(),
        "updated_at":  f.updated_at.isoformat(),
    }


@router.get("")
async def list_filters(db: AsyncSession = Depends(get_db)) -> list[dict]:
    result = await db.execute(select(SavedFilter).order_by(SavedFilter.name))
    return [_row(f) for f in result.scalars().all()]


@router.post("", status_code=201)
async def create_filter(body: SavedFilterCreate, db: AsyncSession = Depends(get_db)) -> dict:
    if body.rule.match_mode not in ("all", "any"):
        raise HTTPException(400, "match_mode must be 'all' or 'any'")
    f = SavedFilter(
        name=body.name.strip(),
        description=body.description,
        rule=body.rule.model_dump(),
    )
    db.add(f)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, f"Filter named '{body.name}' already exists")
    await db.refresh(f)
    return _row(f)


@router.get("/{filter_id}")
async def get_filter(filter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    return _row(await _get_or_404(db, filter_id))


@router.put("/{filter_id}")
async def update_filter(
    filter_id: uuid.UUID, body: SavedFilterUpdate, db: AsyncSession = Depends(get_db)
) -> dict:
    f = await _get_or_404(db, filter_id)
    payload = body.model_dump(exclude_none=True)
    if "rule" in payload:
        if payload["rule"].get("match_mode", "all") not in ("all", "any"):
            raise HTTPException(400, "match_mode must be 'all' or 'any'")
    for k, v in payload.items():
        setattr(f, k, v)
    f.updated_at = datetime.now(timezone.utc)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Filter name conflict")
    await db.refresh(f)
    return _row(f)


@router.delete("/{filter_id}", status_code=204)
async def delete_filter(filter_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> None:
    f = await _get_or_404(db, filter_id)
    await db.delete(f)
    await db.commit()


async def _get_or_404(db: AsyncSession, filter_id: uuid.UUID) -> SavedFilter:
    result = await db.execute(select(SavedFilter).where(SavedFilter.id == filter_id))
    f = result.scalar_one_or_none()
    if not f:
        raise HTTPException(404, f"Filter {filter_id} not found")
    return f
