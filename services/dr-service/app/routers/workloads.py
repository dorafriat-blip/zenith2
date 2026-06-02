"""Workload discovery, tag catalog, filter preview endpoints."""
from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..engine.recovery_resolver import RecoveryResolver
from ..engine.workload_discovery import WorkloadDiscovery, DR_ELIGIBLE_TYPES

router = APIRouter(prefix="/api/v1/dr", tags=["dr-workloads"])

CORE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")


# ── Schemas ───────────────────────────────────────────────────────────────────

class FilterRule(BaseModel):
    include_tags: list[str] = Field(default_factory=list)
    exclude_tags: list[str] = Field(default_factory=list)
    match_mode: str = "all"  # "all" | "any"
    entity_types: list[str] = Field(default_factory=list)
    adapter_ids: list[str] = Field(default_factory=list)
    name_query: str = ""  # case-insensitive substring match against workload name


class DiscoverRequest(BaseModel):
    rule: FilterRule


class PreviewRequest(BaseModel):
    rule: FilterRule
    limit: int = 200


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/eligible-types")
async def eligible_types() -> dict:
    """Static list of entity types eligible for DR plans."""
    return {"types": sorted(DR_ELIGIBLE_TYPES)}


@router.post("/refresh-sources")
async def refresh_sources() -> dict:
    """Trigger on-demand reconcile on every DR-relevant adapter (Veeam/NetApp/K10/Commvault/VMware).

    Called by the failover plan wizard on entry to ensure inventory + restore
    points reflect current state of the source systems.
    """
    types = "veeam,netapp,k10,commvault,vmware"
    async with httpx.AsyncClient(base_url=CORE_URL, timeout=120.0) as client:
        try:
            r = await client.post(f"/api/v1/adapters/reconcile", params={"types": types})
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            raise HTTPException(502, f"Failed to trigger adapter reconcile: {exc}")


@router.get("/tags")
async def tag_catalog() -> dict:
    """Tag catalog grouped by source (vmware, veeam, ontap, user, ...)."""
    return await WorkloadDiscovery(CORE_URL).tag_catalog()


@router.post("/workloads/discover")
async def discover_workloads(body: DiscoverRequest) -> dict:
    """
    Apply a tag filter rule and return matched workloads.
    Used by wizard step 1 ("Select Workloads") and by plan execution
    when a plan is_dynamic (re-evaluated at runtime).
    """
    if body.rule.match_mode not in ("all", "any"):
        raise HTTPException(400, "match_mode must be 'all' or 'any'")

    workloads = await WorkloadDiscovery(CORE_URL).discover(body.rule.model_dump())
    counts: dict[str, int] = {}
    for w in workloads:
        counts[w["type"]] = counts.get(w["type"], 0) + 1
    return {
        "workloads": workloads,
        "total":     len(workloads),
        "counts":    counts,
        "rule":      body.rule.model_dump(),
    }


@router.post("/workloads/preview-filter")
async def preview_filter(body: PreviewRequest) -> dict:
    """
    Lightweight preview that returns only counts + first N matches.
    Used for live filter feedback in the wizard before user commits.
    """
    if body.rule.match_mode not in ("all", "any"):
        raise HTTPException(400, "match_mode must be 'all' or 'any'")

    workloads = await WorkloadDiscovery(CORE_URL).discover(body.rule.model_dump())
    counts: dict[str, int] = {}
    for w in workloads:
        counts[w["type"]] = counts.get(w["type"], 0) + 1
    return {
        "total":      len(workloads),
        "counts":     counts,
        "sample":     workloads[: body.limit],
        "truncated":  len(workloads) > body.limit,
    }


@router.get("/workloads/{entity_id}/restore-points")
async def list_workload_restore_points(entity_id: str, source: str = "replica") -> dict:
    """List restore points available for a single workload, filtered by source.

    source = 'replica'  → Veeam replica restore points only (default; failover)
    source = 'backup'   → Veeam backup restore points
    source = 'all'      → both
    """
    if source not in ("replica", "backup", "all"):
        raise HTTPException(400, "source must be replica|backup|all")

    async with httpx.AsyncClient(base_url=CORE_URL, timeout=15.0) as client:
        ent_resp = await client.get(f"/api/v1/inventory/entities/{entity_id}")
        if not ent_resp.is_success:
            raise HTTPException(404, "Entity not found")
        entity = ent_resp.json()
        rp_resp = await client.get("/api/v1/inventory/backup/restore-points")
        rp_resp.raise_for_status()
        all_rps = rp_resp.json()

    vm_name = entity.get("name", "")
    resolver = RecoveryResolver(CORE_URL)
    points: list[dict] = []
    for rp in all_rps:
        meta = rp.get("metadata") or {}
        algo = str(meta.get("algorithm") or "").lower()
        tags = [str(t).lower() for t in (rp.get("tags") or [])]
        is_replica = ("replica" in algo) or ("replica" in tags)
        is_backup  = not is_replica
        if source == "replica" and not is_replica: continue
        if source == "backup"  and not is_backup:  continue

        rp_name = rp.get("name", "")
        obj_name = meta.get("object_name", "")
        if not (resolver._name_match(vm_name, rp_name) or resolver._name_match(vm_name, obj_name)):
            continue

        ts_str = meta.get("creation_time") or rp.get("created_at") or ""
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")) if ts_str else None
        except Exception:
            ts = None
        points.append({
            "id":           rp["id"],
            "name":         rp_name,
            "object_name":  obj_name,
            "timestamp":    ts.isoformat() if ts else None,
            "source":       "veeam_replica" if is_replica else "veeam_backup",
            "algorithm":    meta.get("algorithm", ""),
            "consistency":  meta.get("consistency", "application"),
            "backup_size_gb": meta.get("backup_size_gb"),
        })
    # Sort newest first
    points.sort(key=lambda p: p["timestamp"] or "", reverse=True)
    return {"entity_id": entity_id, "entity_name": vm_name, "source": source, "points": points}
