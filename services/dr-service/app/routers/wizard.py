"""
Wizard endpoints — one-shot preview / snap / compile / validate.

These wrap the PreviewBuilder so the frontend wizard makes a single
round-trip per step instead of stitching discover→resolve→stages itself.
"""
from __future__ import annotations

import os
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..engine.preview_builder import PreviewBuilder

router = APIRouter(prefix="/api/v1/dr/wizard", tags=["dr-wizard"])

CORE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")


# ── Schemas ───────────────────────────────────────────────────────────────────

class FilterRule(BaseModel):
    include_tags: list[str] = Field(default_factory=list)
    exclude_tags: list[str] = Field(default_factory=list)
    match_mode: str = "all"
    entity_types: list[str] = Field(default_factory=list)
    adapter_ids: list[str] = Field(default_factory=list)
    name_query: str = ""


class PreviewRequest(BaseModel):
    rule: FilterRule | None = None
    workload_ids: list[str] | None = None     # explicit override of rule
    desired_timestamp: str                     # ISO 8601
    overrides: dict[str, dict] = Field(default_factory=dict)
    # overrides shape: {entity_id: {recovery_point: {...}, skip: bool}}


class SnapRequest(BaseModel):
    rule: FilterRule | None = None
    workload_ids: list[str] | None = None
    desired_timestamp: str


class CompileRequest(BaseModel):
    preview_rows: list[dict]
    pre_scripts: list[dict] = Field(default_factory=list)
    post_scripts: list[dict] = Field(default_factory=list)


class ValidateRequest(BaseModel):
    resolved_workloads: list[dict]
    desired_timestamp: str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_ts(ts: str) -> datetime:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(400, f"Invalid timestamp: {ts}")


def _builder() -> PreviewBuilder:
    return PreviewBuilder(CORE_URL)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/preview")
async def build_preview(body: PreviewRequest) -> dict:
    """
    Wizard step 2/3 — one-shot:
      discover workloads (from rule or explicit IDs)
      resolve recovery points for desired_timestamp
      apply per-object overrides
      return preview rows + summary + dependencies + stage assignment
    """
    if body.rule is None and not body.workload_ids:
        raise HTTPException(400, "Provide either rule or workload_ids")
    ts = _parse_ts(body.desired_timestamp)
    rule = body.rule.model_dump() if body.rule else {}
    return await _builder().build_preview(
        rule=rule,
        desired_timestamp=ts,
        explicit_entity_ids=body.workload_ids,
        overrides=body.overrides,
    )


@router.post("/snap-to-common")
async def snap_to_common(body: SnapRequest) -> dict:
    """Find earliest common consistent point and rebuild preview anchored to it."""
    if body.rule is None and not body.workload_ids:
        raise HTTPException(400, "Provide either rule or workload_ids")
    ts = _parse_ts(body.desired_timestamp)
    rule = body.rule.model_dump() if body.rule else {}
    return await _builder().snap_to_common(
        rule=rule,
        desired_timestamp=ts,
        explicit_entity_ids=body.workload_ids,
    )


@router.post("/compile")
async def compile_plan(body: CompileRequest) -> dict:
    """
    Wizard final step — convert approved preview rows into the executable
    plan structure (resolved_workloads + stages + estimated_duration).
    """
    return await _builder().compile_plan(
        preview_rows=body.preview_rows,
        pre_scripts=body.pre_scripts,
        post_scripts=body.post_scripts,
    )


@router.post("/validate")
async def validate_plan(body: ValidateRequest) -> dict:
    """
    Re-validate a saved plan against current inventory before execution.
    Returns issues list with severity (critical/warning/info).
    """
    ts = _parse_ts(body.desired_timestamp)
    return await _builder().validate_plan(body.resolved_workloads, ts)
