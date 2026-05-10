"""
Audit middleware — writes mutating API requests to core-service audit log.
Fire-and-forget: never blocks the response.
"""
from __future__ import annotations

import asyncio
import time

import httpx
import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..config import settings

logger = structlog.get_logger()

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}

# Map path prefix → resource_type
_RESOURCE_MAP = {
    "/api/v1/operations": "operation",
    "/api/v1/adapters": "adapter",
    "/api/v1/secrets": "secret",
    "/api/v1/rbac": "rbac",
    "/api/v1/workflows": "workflow",
    "/api/v1/scripts": "script",
    "/api/v1/system/upgrade": "upgrade",
    "/api/v1/terminal/sessions": "ssh_session",
    "/api/v1/auth/login": "auth",
}

SKIP_PATHS = {"/api/v1/auth/refresh"}


def _resource_type(path: str) -> str | None:
    for prefix, rtype in _RESOURCE_MAP.items():
        if path.startswith(prefix):
            return rtype
    return None


async def _fire(payload: dict) -> None:
    try:
        async with httpx.AsyncClient(base_url=settings.core_service_url, timeout=3.0) as client:
            await client.post("/api/v1/audit/internal", json=payload)
    except Exception as exc:
        logger.debug("audit_middleware.fire_failed", error=str(exc))


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = int((time.monotonic() - start) * 1000)

        path = request.url.path
        if request.method not in MUTATING or path in SKIP_PATHS:
            return response

        resource_type = _resource_type(path)
        if not resource_type:
            return response

        user_id = getattr(request.state, "user_id", None)
        outcome = "success" if response.status_code < 400 else "failure"

        payload = {
            "actor_id": str(user_id) if user_id else None,
            "actor_type": "user",
            "action": f"{request.method.lower()}.{resource_type}",
            "resource_type": resource_type,
            "resource_id": path.split("/")[-1] if len(path.split("/")) > 4 else None,
            "outcome": outcome,
            "details": {"method": request.method, "path": path, "status": response.status_code, "duration_ms": duration_ms},
            "ip_address": request.client.host if request.client else None,
        }

        asyncio.create_task(_fire(payload))
        return response
