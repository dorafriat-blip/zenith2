from __future__ import annotations
import os
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from .database import engine, Base
from .routers import plans, recovery, executions, workloads, filters, wizard
from . import models  # noqa: F401  — register SavedFilter in Base.metadata

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("dr_service.startup", version="0.1.0")
    yield
    await engine.dispose()
    logger.info("dr_service.shutdown")


app = FastAPI(title="Zenith DR Service", version="0.1.0", lifespan=lifespan, docs_url=None)

app.include_router(plans.router)
app.include_router(recovery.router)
app.include_router(executions.router)
app.include_router(workloads.router)
app.include_router(filters.router)
app.include_router(wizard.router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "dr-service"}
