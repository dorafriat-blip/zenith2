"""Plan execution management with SSE progress streaming."""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db, SessionLocal
from ..models import FailoverPlan, PlanExecution
from ..engine.orchestrator import PlanOrchestrator
from ..engine.preview_builder import PreviewBuilder

router = APIRouter(prefix="/api/v1/dr", tags=["dr-executions"])

CORE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")

# In-memory task registry (process-local)
_running_tasks: dict[str, asyncio.Task] = {}


# ── Schemas ───────────────────────────────────────────────────────────────────

class ExecuteRequest(BaseModel):
    is_dry_run: bool = False
    desired_timestamp: str | None = None
    initiated_by: str | None = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _exec_row(e: PlanExecution) -> dict:
    return {
        "id": str(e.id),
        "plan_id": str(e.plan_id),
        "status": e.status,
        "is_dry_run": e.is_dry_run,
        "current_stage": e.current_stage,
        "total_stages": e.total_stages,
        "progress_pct": e.progress_pct,
        "error_message": e.error_message,
        "step_results": e.step_results,
        "initiated_by": str(e.initiated_by) if e.initiated_by else None,
        "started_at": e.started_at.isoformat() if e.started_at else None,
        "completed_at": e.completed_at.isoformat() if e.completed_at else None,
        "created_at": e.created_at.isoformat(),
    }


_TERMINAL_EXEC_STATES = {"completed", "failed", "rolled_back", "cancelled", "dry_run_complete"}
_PLAN_STATUS_ON_TERM = {
    "completed": "completed",
    "dry_run_complete": "ready",
    "failed": "failed",
    "rolled_back": "ready",
    "cancelled": "ready",
}

async def _db_updater(execution_id: uuid.UUID, **fields) -> None:
    """Update execution record fields. When execution reaches a terminal
    state, also reset parent plan.status so plan-level UI unblocks."""
    async with SessionLocal() as db:
        result = await db.execute(select(PlanExecution).where(PlanExecution.id == execution_id))
        ex = result.scalar_one_or_none()
        if not ex:
            return
        for k, v in fields.items():
            setattr(ex, k, v)
        new_status = fields.get("status") or ex.status
        if new_status in _TERMINAL_EXEC_STATES:
            plan_result = await db.execute(select(FailoverPlan).where(FailoverPlan.id == ex.plan_id))
            plan = plan_result.scalar_one_or_none()
            if plan and plan.status == "executing":
                plan.status = _PLAN_STATUS_ON_TERM.get(new_status, "ready")
                if new_status == "completed":
                    plan.last_executed_at = datetime.now(timezone.utc)
        await db.commit()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/plans/{plan_id}/execute", status_code=202)
async def execute_plan(
    plan_id: uuid.UUID,
    body: ExecuteRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Create and start a plan execution."""
    result = await db.execute(select(FailoverPlan).where(FailoverPlan.id == plan_id))
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "Plan not found")
    if plan.status == "executing":
        raise HTTPException(409, "Plan is already executing")

    ts = None
    if body.desired_timestamp:
        ts = datetime.fromisoformat(body.desired_timestamp.replace("Z", "+00:00"))
    effective_ts = ts or plan.desired_timestamp

    # Dynamic plan: re-discover + re-resolve at execute time so newly tagged
    # workloads are picked up and recovery points reflect current state.
    resolved_workloads = plan.resolved_workloads
    stages = plan.stages
    if plan.is_dynamic and plan.tag_filters and effective_ts:
        builder = PreviewBuilder(CORE_URL)
        rule = plan.tag_filters if isinstance(plan.tag_filters, dict) else (
            plan.tag_filters[0] if plan.tag_filters else {}
        )
        try:
            preview = await builder.build_preview(rule=rule, desired_timestamp=effective_ts)
            compiled = await builder.compile_plan(
                preview_rows=preview["preview_rows"],
                pre_scripts=plan.pre_scripts,
                post_scripts=plan.post_scripts,
            )
            resolved_workloads = compiled["resolved_workloads"]
            stages = compiled["stages"]
            # Persist refreshed plan state
            plan.resolved_workloads = resolved_workloads
            plan.stages = stages
            plan.estimated_duration_seconds = compiled["estimated_duration_seconds"]
        except Exception as exc:
            raise HTTPException(500, f"Dynamic plan refresh failed: {exc}")

    if not stages:
        raise HTTPException(400, "Plan has no execution stages — complete the wizard first")

    exec_record = PlanExecution(
        plan_id=plan_id,
        status="pending",
        is_dry_run=body.is_dry_run,
        desired_timestamp=effective_ts,
        total_stages=len(stages),
        initiated_by=uuid.UUID(body.initiated_by) if body.initiated_by else None,
    )
    db.add(exec_record)
    plan.status = "executing"
    await db.commit()
    await db.refresh(exec_record)

    orch = PlanOrchestrator(CORE_URL)
    plan_dict = {"stages": stages, "resolved_workloads": resolved_workloads}
    task = asyncio.create_task(
        orch.execute(exec_record.id, plan_dict, body.is_dry_run, _db_updater),
        name=f"dr-exec-{exec_record.id}",
    )
    _running_tasks[str(exec_record.id)] = task
    task.add_done_callback(lambda t: _running_tasks.pop(str(exec_record.id), None))

    return _exec_row(exec_record)


@router.get("/plans/{plan_id}/executions")
async def list_plan_executions(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> list[dict]:
    result = await db.execute(
        select(PlanExecution)
        .where(PlanExecution.plan_id == plan_id)
        .order_by(PlanExecution.created_at.desc())
    )
    return [_exec_row(e) for e in result.scalars().all()]


@router.get("/executions/{exec_id}")
async def get_execution(exec_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(PlanExecution).where(PlanExecution.id == exec_id))
    ex = result.scalar_one_or_none()
    if not ex:
        raise HTTPException(404, "Execution not found")
    return _exec_row(ex)


@router.get("/executions/{exec_id}/stream")
async def stream_execution(exec_id: uuid.UUID) -> StreamingResponse:
    """Server-Sent Events stream for live execution progress."""
    async def event_generator():
        prev_pct = -1
        prev_step_count = 0
        consecutive_terminal = 0

        while True:
            async with SessionLocal() as db:
                result = await db.execute(select(PlanExecution).where(PlanExecution.id == exec_id))
                ex = result.scalar_one_or_none()

            if not ex:
                yield f"event: error\ndata: {json.dumps({'error': 'Execution not found'})}\n\n"
                return

            data = _exec_row(ex)
            step_count = len(ex.step_results)
            changed = ex.progress_pct != prev_pct or step_count != prev_step_count

            if changed:
                yield f"data: {json.dumps(data)}\n\n"
                prev_pct = ex.progress_pct
                prev_step_count = step_count

            if ex.status in ("completed", "failed", "rolled_back", "cancelled", "dry_run_complete"):
                consecutive_terminal += 1
                if consecutive_terminal >= 2:
                    yield f"event: done\ndata: {json.dumps(data)}\n\n"
                    return
            else:
                consecutive_terminal = 0

            await asyncio.sleep(2)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/plans/{plan_id}/force-abort", status_code=202)
async def force_abort_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Force-clear a plan stuck in 'executing' state. Cancels any
    pending/running/rolling_back executions and resets plan.status to ready."""
    plan_result = await db.execute(select(FailoverPlan).where(FailoverPlan.id == plan_id))
    plan = plan_result.scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "Plan not found")

    # Cancel any active executions
    active_result = await db.execute(
        select(PlanExecution).where(
            PlanExecution.plan_id == plan_id,
            PlanExecution.status.in_(["pending", "running", "rolling_back"]),
        )
    )
    cancelled_ids: list[str] = []
    for ex in active_result.scalars().all():
        task = _running_tasks.pop(str(ex.id), None)
        if task and not task.done():
            task.cancel()
        ex.status = "cancelled"
        ex.error_message = (ex.error_message or "") + " | force-aborted (plan-level)"
        ex.completed_at = datetime.now(timezone.utc)
        cancelled_ids.append(str(ex.id))

    if plan.status == "executing":
        plan.status = "ready"

    await db.commit()
    return {"plan_id": str(plan_id), "plan_status": plan.status, "cancelled_executions": cancelled_ids}


@router.post("/executions/{exec_id}/cancel", status_code=202)
async def cancel_execution(exec_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Abort a stuck/running execution. Forces status=cancelled even if the
    in-memory task ref is missing (e.g. dr-service was restarted)."""
    result = await db.execute(select(PlanExecution).where(PlanExecution.id == exec_id))
    ex = result.scalar_one_or_none()
    if not ex:
        raise HTTPException(404, "Execution not found")
    if ex.status not in ("pending", "running"):
        raise HTTPException(409, f"Cannot cancel execution in status: {ex.status}")

    # Best-effort: cancel the asyncio task if we still hold a ref
    task = _running_tasks.pop(str(exec_id), None)
    if task and not task.done():
        task.cancel()

    ex.status = "cancelled"
    ex.error_message = (ex.error_message or "") + " | manually cancelled by user"
    ex.completed_at = datetime.now(timezone.utc)

    # Reset parent plan status so it unblocks for re-execution
    plan_result = await db.execute(select(FailoverPlan).where(FailoverPlan.id == ex.plan_id))
    plan = plan_result.scalar_one_or_none()
    if plan and plan.status == "executing":
        plan.status = "ready"

    await db.commit()
    return _exec_row(ex)


@router.post("/executions/{exec_id}/rollback", status_code=202)
async def rollback_execution(exec_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Manually revert a finished/cancelled execution by replaying rollback
    operations for every step that completed successfully."""
    result = await db.execute(select(PlanExecution).where(PlanExecution.id == exec_id))
    ex = result.scalar_one_or_none()
    if not ex:
        raise HTTPException(404, "Execution not found")
    if ex.status not in ("failed", "cancelled", "completed", "dry_run_complete"):
        raise HTTPException(409, f"Cannot rollback execution in status: {ex.status}")
    if ex.status == "dry_run_complete":
        raise HTTPException(409, "Dry-run executions made no real changes — nothing to rollback")

    # Pull plan to find rollback_type per step
    plan_result = await db.execute(select(FailoverPlan).where(FailoverPlan.id == ex.plan_id))
    plan = plan_result.scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "Parent plan not found")

    step_by_name: dict[str, dict] = {}
    for stage in (plan.stages or []):
        for s in stage.get("steps", []):
            step_by_name[s.get("name", "")] = s

    completed = [
        r for r in (ex.step_results or [])
        if r.get("status") == "completed" and not r.get("name", "").startswith("[ROLLBACK]")
    ]
    rollback_steps: list[dict] = []
    for r in reversed(completed):
        plan_step = step_by_name.get(r.get("name", ""))
        if not plan_step or not plan_step.get("rollback_type"):
            continue
        rollback_steps.append({**plan_step, "type": plan_step["rollback_type"]})

    if not rollback_steps:
        raise HTTPException(409, "No rollback-capable steps were completed for this execution")

    ex.status = "rolling_back"
    ex.error_message = (ex.error_message or "") + " | manual rollback initiated"
    await db.commit()

    orchestrator = PlanOrchestrator(CORE_URL)
    task = asyncio.create_task(orchestrator._rollback(exec_id, rollback_steps, list(ex.step_results or []), _db_updater))
    _running_tasks[str(exec_id)] = task
    return {"status": "rolling_back", "steps_queued": len(rollback_steps)}
