"""Recovery point resolution and workload discovery endpoints."""
from __future__ import annotations

import os
from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from ..engine.recovery_resolver import RecoveryResolver
from ..engine.dependency_mapper import DependencyMapper

router = APIRouter(prefix="/api/v1/dr", tags=["dr-recovery"])

CORE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")


class ResolveRequest(BaseModel):
    entity_ids: list[str]
    desired_timestamp: str  # ISO 8601


class CommonPointRequest(BaseModel):
    entity_ids: list[str]
    desired_timestamp: str


class DependencyRequest(BaseModel):
    entity_ids: list[str]


class StagesRequest(BaseModel):
    resolved_workloads: list[dict]
    pre_scripts: list = []
    post_scripts: list = []


@router.post("/resolve-recovery-points")
async def resolve_recovery_points(body: ResolveRequest) -> dict:
    """
    For each entity + desired timestamp, find the best available recovery point.
    Returns resolution results with delta, consistency, warnings.
    """
    ts = datetime.fromisoformat(body.desired_timestamp.replace("Z", "+00:00"))
    resolver = RecoveryResolver(CORE_URL)
    results = await resolver.resolve_workload_set(body.entity_ids, ts)
    return {"results": results, "desired_timestamp": body.desired_timestamp}


@router.post("/common-recovery-point")
async def find_common_point(body: CommonPointRequest) -> dict:
    """Find the nearest timestamp where all workloads have a consistent recovery point."""
    ts = datetime.fromisoformat(body.desired_timestamp.replace("Z", "+00:00"))
    resolver = RecoveryResolver(CORE_URL)
    common = await resolver.find_common_consistent_point(body.entity_ids, ts)
    return {"common_timestamp": common.isoformat() if common else None}


@router.post("/dependencies")
async def resolve_dependencies(body: DependencyRequest) -> dict:
    """Build dependency map for a set of workload entities."""
    mapper = DependencyMapper(CORE_URL)
    dep_map = await mapper.build_dependency_map(body.entity_ids)
    return {"dependencies": dep_map}


@router.post("/generate-stages")
async def generate_stages(body: StagesRequest) -> dict:
    """Auto-generate execution stages from resolved workloads."""
    mapper = DependencyMapper(CORE_URL)
    stages = mapper.build_execution_stages(
        body.resolved_workloads, body.pre_scripts, body.post_scripts
    )
    total_steps = sum(len(s["steps"]) for s in stages)
    est_duration = total_steps * 45  # ~45s per step estimate
    return {"stages": stages, "estimated_duration_seconds": est_duration}
