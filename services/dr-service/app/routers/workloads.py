"""Workload discovery, tag catalog, filter preview endpoints."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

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
