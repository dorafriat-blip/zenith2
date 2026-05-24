"""
DR Plan Execution Orchestrator.

State machine:
  pending → running → completed
                    → failed → rolled_back (if rollback succeeds)
                    → cancelled

Execution loop:
  For each stage (sequential):
    For each step in stage (sequential within stage):
      dispatch step via core-service operations API
      poll for completion
      on failure: retry up to max_retries
      on exhausted retries: mark execution failed, trigger rollback
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

import httpx
import structlog

logger = structlog.get_logger()

_POLL_INTERVAL = 5   # seconds between operation status polls
_OP_TIMEOUT    = 600 # seconds max for a single step


class PlanOrchestrator:
    def __init__(self, core_service_url: str) -> None:
        self._core = core_service_url

    async def execute(
        self,
        execution_id: uuid.UUID,
        plan: dict,
        is_dry_run: bool,
        db_updater,  # callable(execution_id, **fields) → None
    ) -> None:
        """Main execution entry point. Called as asyncio task."""
        stages = plan.get("stages", [])
        total_stages = len(stages)

        await db_updater(
            execution_id,
            status="running",
            started_at=datetime.now(timezone.utc),
            total_stages=total_stages,
        )

        step_results: list[dict] = []
        rollback_steps: list[dict] = []

        try:
            for stage in stages:
                stage_num  = stage["stage"]
                stage_name = stage["name"]
                steps      = stage["steps"]

                logger.info("orchestrator.stage_start", execution=str(execution_id),
                            stage=stage_num, name=stage_name)

                await db_updater(execution_id, current_stage=stage_num,
                                 progress_pct=int((stage_num / max(total_stages, 1)) * 100))

                for step in steps:
                    result = await self._execute_step(
                        step, is_dry_run, stage_num, step_results
                    )
                    step_results.append(result)
                    await db_updater(execution_id, step_results=step_results)

                    if result["status"] == "completed" and step.get("rollback_type"):
                        rollback_steps.insert(0, {**step, "type": step["rollback_type"]})

                    if result["status"] == "failed" and not step.get("continue_on_failure"):
                        await db_updater(
                            execution_id,
                            status="failed",
                            error_message=result.get("error", "Step failed"),
                            step_results=step_results,
                        )
                        if rollback_steps:
                            await self._rollback(execution_id, rollback_steps, step_results, db_updater)
                        return

            final_status = "dry_run_complete" if is_dry_run else "completed"
            await db_updater(
                execution_id,
                status=final_status,
                progress_pct=100,
                completed_at=datetime.now(timezone.utc),
                step_results=step_results,
            )
            logger.info("orchestrator.completed", execution=str(execution_id), dry_run=is_dry_run)

        except asyncio.CancelledError:
            await db_updater(execution_id, status="cancelled",
                             completed_at=datetime.now(timezone.utc))
        except Exception as exc:
            logger.exception("orchestrator.fatal_error", execution=str(execution_id))
            await db_updater(execution_id, status="failed",
                             error_message=str(exc),
                             completed_at=datetime.now(timezone.utc))

    async def _execute_step(
        self, step: dict, is_dry_run: bool,
        stage: int, prior_results: list[dict],
    ) -> dict:
        name       = step["name"]
        step_type  = step["type"]
        entity_id  = step.get("entity_id", "")
        adapter_id = step.get("adapter_id", "")
        params     = step.get("params", {})
        max_retries= step.get("max_retries", 2)

        base = {
            "stage": stage,
            "name": name,
            "type": step_type,
            "entity_id": entity_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "log": [],
        }

        if is_dry_run:
            await asyncio.sleep(0.2)  # simulate work
            return {**base, "status": "completed", "result": {"dry_run": True, "simulated": True}}

        for attempt in range(max_retries + 1):
            try:
                result = await self._dispatch_operation(step_type, entity_id, adapter_id, params)
                return {
                    **base,
                    "status": "completed",
                    "result": result,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "attempts": attempt + 1,
                }
            except Exception as exc:
                err = str(exc)
                logger.warning("orchestrator.step_failed", name=name,
                               attempt=attempt, max_retries=max_retries, error=err)
                if attempt < max_retries:
                    backoff = 10 * (attempt + 1)
                    base["log"].append(f"Attempt {attempt+1} failed: {err}. Retrying in {backoff}s…")
                    await asyncio.sleep(backoff)
                else:
                    return {
                        **base,
                        "status": "failed",
                        "error": err,
                        "completed_at": datetime.now(timezone.utc).isoformat(),
                        "attempts": attempt + 1,
                    }
        return {**base, "status": "failed", "error": "Max retries exceeded"}

    async def _dispatch_operation(
        self, op_type: str, entity_id: str, adapter_id: str, params: dict
    ) -> dict:
        """Submit operation to core-service and poll for completion."""
        body = {
            "type": op_type,
            "target_entity_id": entity_id or "00000000-0000-0000-0000-000000000000",
            "target_adapter_id": adapter_id or "00000000-0000-0000-0000-000000000000",
            "parameters": params,
            "requested_by": "00000000-0000-0000-0000-000000000001",  # dr-service service account
            "reason": "DR Plan Execution",
        }

        async with httpx.AsyncClient(base_url=self._core, timeout=30.0) as client:
            resp = await client.post("/api/v1/operations", json=body)
            resp.raise_for_status()
            op = resp.json()
            op_id = op["id"]

            # Poll until terminal
            deadline = asyncio.get_event_loop().time() + _OP_TIMEOUT
            while asyncio.get_event_loop().time() < deadline:
                poll = await client.get(f"/api/v1/operations/{op_id}")
                poll.raise_for_status()
                data = poll.json()
                status = data.get("status", "pending")
                if status in ("completed", "failed", "cancelled", "rolled_back"):
                    if status != "completed":
                        raise RuntimeError(
                            data.get("error_message") or f"Operation {op_id} ended with status {status}"
                        )
                    return data.get("result") or {}
                await asyncio.sleep(_POLL_INTERVAL)

            raise TimeoutError(f"Operation {op_id} timed out after {_OP_TIMEOUT}s")

    async def _rollback(
        self, execution_id: uuid.UUID, rollback_steps: list[dict],
        step_results: list[dict], db_updater,
    ) -> None:
        logger.info("orchestrator.rollback_start", execution=str(execution_id),
                    steps=len(rollback_steps))
        for step in rollback_steps:
            try:
                result = await self._dispatch_operation(
                    step["type"], step.get("entity_id", ""),
                    step.get("adapter_id", ""), step.get("params", {})
                )
                step_results.append({
                    "name": f"[ROLLBACK] {step['name']}", "type": step["type"],
                    "status": "completed", "result": result,
                    "started_at": datetime.now(timezone.utc).isoformat(),
                })
            except Exception as exc:
                logger.error("orchestrator.rollback_step_failed",
                             name=step["name"], error=str(exc))
                step_results.append({
                    "name": f"[ROLLBACK] {step['name']}", "type": step["type"],
                    "status": "failed", "error": str(exc),
                    "started_at": datetime.now(timezone.utc).isoformat(),
                })

        await db_updater(execution_id, status="rolled_back",
                         completed_at=datetime.now(timezone.utc),
                         step_results=step_results)
