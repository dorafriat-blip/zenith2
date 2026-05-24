from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .middleware.auth import AuthMiddleware
from .middleware.audit import AuditMiddleware
from .routers import auth, core, graph, metrics, secrets, system, workflows, terminal, dr

logger = structlog.get_logger()

STATIC_DIR = Path(__file__).parent / "static"
INDEX_HTML = STATIC_DIR / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("api_gateway.startup", spa_available=INDEX_HTML.exists())
    yield
    logger.info("api_gateway.shutdown")


app = FastAPI(title="Zenith API Gateway", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)

app.add_middleware(AuditMiddleware)
app.add_middleware(AuthMiddleware)

# API routes
app.include_router(auth.router)
app.include_router(core.router)
app.include_router(graph.router)
app.include_router(metrics.router)
app.include_router(secrets.router)
app.include_router(system.router)
app.include_router(workflows.router)
app.include_router(terminal.router)
app.include_router(dr.router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "api-gateway"}


# Serve static assets (JS/CSS chunks)
if (STATIC_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(STATIC_DIR / "assets")), name="assets")


# SPA catch-all — serve index.html for all frontend routes
@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str, request: Request) -> FileResponse:
    if INDEX_HTML.exists():
        return FileResponse(str(INDEX_HTML), media_type="text/html")
    return HTMLResponse("<h1>Zenith</h1><p>Frontend not built. Run: make build-frontend</p>", status_code=200)
