from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
import structlog
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from pydantic import BaseModel

from .session_manager import init_registry, get_registry

logger = structlog.get_logger()

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/3")
VAULT_SERVICE_URL = os.environ.get("VAULT_SERVICE_URL", "http://vault-service:8003")
AUTH_SERVICE_URL = os.environ.get("AUTH_SERVICE_URL", "http://auth-service:8002")


@asynccontextmanager
async def lifespan(app: FastAPI):
    redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)
    init_registry(redis_client)
    logger.info("terminal_service.startup")
    yield
    await redis_client.aclose()


app = FastAPI(title="Zenith Terminal Service", lifespan=lifespan, docs_url=None)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "terminal-service"}


class ConnectRequest(BaseModel):
    hostname: str
    port: int = 22
    username: str
    password: str | None = None
    secret_ref: str | None = None   # vault secret reference for SSH key/password
    user_id: str


@app.post("/api/v1/terminal/sessions")
async def create_session(req: ConnectRequest) -> dict:
    registry = get_registry()
    session = registry.create_session(req.user_id, req.hostname)

    password = req.password
    private_key = None

    if req.secret_ref and not password:
        try:
            async with httpx.AsyncClient(base_url=VAULT_SERVICE_URL, timeout=5.0) as client:
                resp = await client.get(f"/secrets/{req.secret_ref}/value")
                if resp.status_code == 200:
                    password = resp.json().get("value")
        except Exception as exc:
            logger.warning("terminal.vault_fetch_failed", error=str(exc))

    try:
        await session.connect(req.hostname, req.port, req.username, password, private_key)
    except Exception as exc:
        registry.remove_session(session.session_id)
        raise HTTPException(400, f"SSH connection failed: {exc}")

    return {"session_id": session.session_id, "hostname": req.hostname}


@app.websocket("/api/v1/terminal/ws/{session_id}")
async def terminal_ws(ws: WebSocket, session_id: str) -> None:
    registry = get_registry()
    session = registry.get_session(session_id)
    if not session:
        await ws.close(code=4004)
        return

    await ws.accept()
    logger.info("terminal.ws_connected", session=session_id)
    try:
        await session.bridge(ws)
    except WebSocketDisconnect:
        pass
    finally:
        await session.disconnect()
        registry.remove_session(session_id)
        logger.info("terminal.ws_closed", session=session_id)


@app.get("/api/v1/terminal/sessions")
async def list_sessions(user_id: str) -> list[dict]:
    return get_registry().list_sessions(user_id)


@app.delete("/api/v1/terminal/sessions/{session_id}", status_code=204)
async def kill_session(session_id: str) -> None:
    registry = get_registry()
    session = registry.get_session(session_id)
    if session:
        await session.disconnect()
        registry.remove_session(session_id)
