from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Form
from pydantic import BaseModel
from sqlalchemy import select, update, delete

from .database import engine, SessionLocal, Base
from .models import Script, Workflow, WorkflowExecution
from .workflow_engine import execute_workflow

logger = structlog.get_logger()

VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("orchestration_service.startup")
    yield
    await engine.dispose()


app = FastAPI(title="Zenith Orchestration Service", lifespan=lifespan, docs_url=None)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "orchestration-service"}


# ── Script CRUD ───────────────────────────────────────────────────────────────

def _script_to_dict(s: Script) -> dict:
    return {
        "id": str(s.id),
        "name": s.name,
        "language": s.language,
        "description": s.description,
        "content": s.content,
        "size": len(s.content.encode()),
        "created_at": s.created_at.isoformat(),
        "updated_at": s.updated_at.isoformat(),
    }


@app.post("/api/v1/scripts", status_code=201)
async def upload_script(
    file: UploadFile = File(...),
    language: str = Form("python"),
    description: str = Form(""),
) -> dict:
    content = (await file.read()).decode("utf-8", errors="replace")
    name = file.filename or "unnamed_script"
    async with SessionLocal() as db:
        script = Script(
            name=name,
            language=language,
            description=description or None,
            content=content,
        )
        db.add(script)
        await db.commit()
        await db.refresh(script)
    return _script_to_dict(script)


@app.get("/api/v1/scripts")
async def list_scripts() -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(select(Script).order_by(Script.created_at.desc()))
        return [_script_to_dict(s) for s in result.scalars().all()]


@app.get("/api/v1/scripts/{script_id}")
async def get_script(script_id: str) -> dict:
    async with SessionLocal() as db:
        s = await db.get(Script, uuid.UUID(script_id))
        if not s:
            raise HTTPException(404, "Script not found")
        return _script_to_dict(s)


@app.delete("/api/v1/scripts/{script_id}", status_code=204)
async def delete_script(script_id: str) -> None:
    async with SessionLocal() as db:
        s = await db.get(Script, uuid.UUID(script_id))
        if s:
            await db.delete(s)
            await db.commit()


@app.post("/api/v1/scripts/{script_id}/run")
async def run_script(script_id: str, background_tasks: BackgroundTasks, body: dict = {}) -> dict:
    async with SessionLocal() as db:
        s = await db.get(Script, uuid.UUID(script_id))
        if not s:
            raise HTTPException(404, "Script not found")
        script_data = _script_to_dict(s)

    exec_id = str(uuid.uuid4())
    step = {
        "type": "run-script",
        "script": script_data["content"],
        "language": script_data["language"],
        "secret_refs": body.get("secret_refs", {}),
    }
    workflow_stub = {"steps": [step]}

    async with SessionLocal() as db:
        execution = WorkflowExecution(
            id=uuid.UUID(exec_id),
            workflow_id=uuid.uuid4(),
            status="running",
        )
        db.add(execution)
        await db.commit()

    background_tasks.add_task(_run_adhoc, exec_id, workflow_stub)
    return {"execution_id": exec_id, "status": "running"}


async def _run_adhoc(exec_id: str, workflow_stub: dict) -> None:
    try:
        result = await execute_workflow(workflow_stub, exec_id, VAULT_SERVICE_URL)
        async with SessionLocal() as db:
            await db.execute(
                update(WorkflowExecution)
                .where(WorkflowExecution.id == uuid.UUID(exec_id))
                .values(status=result["status"], results=result.get("results", []),
                        completed_at=datetime.now(timezone.utc))
            )
            await db.commit()
    except Exception as exc:
        async with SessionLocal() as db:
            await db.execute(
                update(WorkflowExecution)
                .where(WorkflowExecution.id == uuid.UUID(exec_id))
                .values(status="failed", error=str(exc),
                        completed_at=datetime.now(timezone.utc))
            )
            await db.commit()


# ── Workflow CRUD ─────────────────────────────────────────────────────────────

def _wf_to_dict(w: Workflow) -> dict:
    return {
        "id": str(w.id),
        "name": w.name,
        "description": w.description,
        "trigger_type": w.trigger_type,
        "trigger_config": w.trigger_config,
        "steps": w.steps,
        "enabled": w.enabled,
        "created_at": w.created_at.isoformat(),
        "updated_at": w.updated_at.isoformat(),
    }


class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    trigger_type: str = "manual"
    trigger_config: dict = {}
    steps: list[dict] = []
    enabled: bool = True


@app.post("/api/v1/workflows", status_code=201)
async def create_workflow(body: WorkflowCreate) -> dict:
    async with SessionLocal() as db:
        wf = Workflow(**body.model_dump())
        db.add(wf)
        await db.commit()
        await db.refresh(wf)
        return _wf_to_dict(wf)


@app.get("/api/v1/workflows")
async def list_workflows() -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(select(Workflow).order_by(Workflow.created_at.desc()))
        return [_wf_to_dict(w) for w in result.scalars().all()]


@app.get("/api/v1/workflows/{wf_id}")
async def get_workflow(wf_id: str) -> dict:
    async with SessionLocal() as db:
        w = await db.get(Workflow, uuid.UUID(wf_id))
        if not w:
            raise HTTPException(404, "Workflow not found")
        return _wf_to_dict(w)


@app.put("/api/v1/workflows/{wf_id}")
async def update_workflow(wf_id: str, body: WorkflowCreate) -> dict:
    async with SessionLocal() as db:
        w = await db.get(Workflow, uuid.UUID(wf_id))
        if not w:
            raise HTTPException(404, "Workflow not found")
        for k, v in body.model_dump().items():
            setattr(w, k, v)
        w.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(w)
        return _wf_to_dict(w)


@app.delete("/api/v1/workflows/{wf_id}", status_code=204)
async def delete_workflow(wf_id: str) -> None:
    async with SessionLocal() as db:
        w = await db.get(Workflow, uuid.UUID(wf_id))
        if w:
            await db.delete(w)
            await db.commit()


@app.post("/api/v1/workflows/{wf_id}/trigger")
async def trigger_workflow(wf_id: str, background_tasks: BackgroundTasks) -> dict:
    async with SessionLocal() as db:
        w = await db.get(Workflow, uuid.UUID(wf_id))
        if not w:
            raise HTTPException(404, "Workflow not found")
        wf_data = _wf_to_dict(w)
        execution = WorkflowExecution(workflow_id=uuid.UUID(wf_id), status="running")
        db.add(execution)
        await db.commit()
        exec_id = str(execution.id)

    background_tasks.add_task(_run_execution, exec_id, wf_id, wf_data)
    return {"execution_id": exec_id, "status": "running"}


async def _run_execution(exec_id: str, wf_id: str, wf_data: dict) -> None:
    try:
        # Resolve any script_id references to actual script content
        resolved_steps = []
        async with SessionLocal() as db:
            for step in wf_data.get("steps", []):
                if step.get("type") == "run-script" and step.get("script_id"):
                    s = await db.get(Script, uuid.UUID(step["script_id"]))
                    if s:
                        step = {**step, "script": s.content, "language": s.language}
                resolved_steps.append(step)

        resolved = {**wf_data, "steps": resolved_steps}
        result = await execute_workflow(resolved, exec_id, VAULT_SERVICE_URL)

        async with SessionLocal() as db:
            await db.execute(
                update(WorkflowExecution)
                .where(WorkflowExecution.id == uuid.UUID(exec_id))
                .values(status=result["status"], results=result.get("results", []),
                        completed_at=datetime.now(timezone.utc))
            )
            await db.commit()
    except Exception as exc:
        async with SessionLocal() as db:
            await db.execute(
                update(WorkflowExecution)
                .where(WorkflowExecution.id == uuid.UUID(exec_id))
                .values(status="failed", error=str(exc),
                        completed_at=datetime.now(timezone.utc))
            )
            await db.commit()


def _exec_to_dict(e: WorkflowExecution) -> dict:
    return {
        "id": str(e.id),
        "workflow_id": str(e.workflow_id),
        "status": e.status,
        "started_at": e.started_at.isoformat(),
        "completed_at": e.completed_at.isoformat() if e.completed_at else None,
        "results": e.results,
        "error": e.error,
    }


@app.get("/api/v1/workflows/{wf_id}/executions")
async def list_executions(wf_id: str) -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(
            select(WorkflowExecution)
            .where(WorkflowExecution.workflow_id == uuid.UUID(wf_id))
            .order_by(WorkflowExecution.started_at.desc())
            .limit(50)
        )
        return [_exec_to_dict(e) for e in result.scalars().all()]


@app.get("/api/v1/workflows/executions/{exec_id}")
async def get_execution(exec_id: str) -> dict:
    async with SessionLocal() as db:
        e = await db.get(WorkflowExecution, uuid.UUID(exec_id))
        if not e:
            raise HTTPException(404, "Execution not found")
        return _exec_to_dict(e)


@app.get("/api/v1/executions")
async def list_all_executions(limit: int = 20) -> list[dict]:
    async with SessionLocal() as db:
        result = await db.execute(
            select(WorkflowExecution)
            .order_by(WorkflowExecution.started_at.desc())
            .limit(limit)
        )
        return [_exec_to_dict(e) for e in result.scalars().all()]
