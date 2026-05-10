from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..services import entity_service
from ..models.entity import Entity

router = APIRouter(prefix="/inventory", tags=["inventory"])


def _row_to_dict(e: Entity) -> dict:
    user_tags = getattr(e, "user_tags", []) or []
    return {
        "id": str(e.id),
        "type": e.type,
        "external_id": e.external_id,
        "source_adapter_id": str(e.source_adapter_id),
        "name": e.name,
        "status": e.status,
        "metadata": e.metadata_,
        "tags": e.tags,
        "user_tags": user_tags,
        "all_tags": list({*e.tags, *user_tags}),
        "type_data": e.type_data,
        "created_at": e.created_at.isoformat(),
        "updated_at": e.updated_at.isoformat(),
        "last_seen_at": e.last_seen_at.isoformat(),
    }


@router.get("/vms")
async def list_vms(
    adapter_id: str | None = None,
    status: str | None = None,
    limit: int = Query(default=200, le=1000),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    entities = await entity_service.list_entities(
        db, entity_type="virtual_machine",
        adapter_id=uuid.UUID(adapter_id) if adapter_id else None,
        status=status, limit=limit, offset=offset,
    )
    return [_row_to_dict(e) for e in entities]


@router.get("/vms/{entity_id}")
async def get_vm(entity_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    e = await entity_service.get_entity(db, entity_id)
    if not e or e.type != "virtual_machine":
        from fastapi import HTTPException
        raise HTTPException(404, "Not found")
    return _row_to_dict(e)


@router.get("/hosts")
async def list_hosts(
    adapter_id: str | None = None,
    status: str | None = None,
    limit: int = Query(default=200, le=1000),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    entities = await entity_service.list_entities(
        db, entity_type="host",
        adapter_id=uuid.UUID(adapter_id) if adapter_id else None,
        status=status, limit=limit, offset=offset,
    )
    return [_row_to_dict(e) for e in entities]


@router.get("/storage/volumes")
async def list_volumes(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="volume")]


@router.get("/storage/luns")
async def list_luns(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="lun")]


@router.get("/storage/datastores")
async def list_datastores(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="datastore")]


@router.get("/network/devices")
async def list_network_devices(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="network_device")]


@router.get("/network/ports")
async def list_ports(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="port")]


@router.get("/network/vlans")
async def list_vlans(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="vlan")]


@router.get("/kubernetes/clusters")
async def list_clusters(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="kubernetes_cluster")]


@router.get("/kubernetes/nodes")
async def list_k8s_nodes(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="kubernetes_node")]


@router.get("/kubernetes/pods")
async def list_pods(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="kubernetes_pod")]


@router.get("/physical")
async def list_physical(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="physical_server")]


@router.get("/backup/jobs")
async def list_backup_jobs(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="backup_job")]


@router.get("/backup/restore-points")
async def list_restore_points(db: AsyncSession = Depends(get_db)) -> list[dict]:
    return [_row_to_dict(e) for e in await entity_service.list_entities(db, entity_type="restore_point")]


@router.patch("/entities/{entity_id}/tags")
async def update_entity_tags(
    entity_id: uuid.UUID,
    body: dict,
    db: AsyncSession = Depends(get_db),
) -> dict:
    from sqlalchemy import select, update as sql_update
    from ..models.entity import Entity
    user_tags = body.get("user_tags", [])
    if not isinstance(user_tags, list):
        from fastapi import HTTPException
        raise HTTPException(400, "user_tags must be a list")
    # Deduplicate, lowercase, strip
    clean = sorted({t.strip().lower() for t in user_tags if t.strip()})
    await db.execute(
        sql_update(Entity).where(Entity.id == entity_id).values(user_tags=clean)
    )
    await db.commit()
    result = await db.execute(select(Entity).where(Entity.id == entity_id))
    e = result.scalar_one_or_none()
    if not e:
        from fastapi import HTTPException
        raise HTTPException(404, "Entity not found")
    return _row_to_dict(e)


@router.get("/entities/{entity_id}")
async def get_entity(entity_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    from sqlalchemy import select
    from ..models.entity import Entity
    result = await db.execute(select(Entity).where(Entity.id == entity_id))
    e = result.scalar_one_or_none()
    if not e:
        from fastapi import HTTPException
        raise HTTPException(404, "Entity not found")
    return _row_to_dict(e)


@router.get("/search")
async def search(
    q: str,
    entity_type: str | None = None,
    adapter_id: str | None = None,
    limit: int = Query(default=50, le=200),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    from sqlalchemy import select, or_
    from ..models.entity import Entity
    stmt = select(Entity).where(Entity.name.ilike(f"%{q}%"))
    if entity_type:
        stmt = stmt.where(Entity.type == entity_type)
    if adapter_id:
        stmt = stmt.where(Entity.source_adapter_id == uuid.UUID(adapter_id))
    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    return [_row_to_dict(e) for e in result.scalars().all()]
