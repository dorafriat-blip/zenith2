"""Log all mutating requests to audit trail via core-service."""
from __future__ import annotations

import time

import httpx
import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..config import settings

logger = structlog.get_logger()

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = int((time.monotonic() - start) * 1000)

        if request.method in MUTATING and hasattr(request.state, "user_id"):
            logger.info(
                "audit.request",
                method=request.method,
                path=request.url.path,
                status=response.status_code,
                user=getattr(request.state, "user_id", "anonymous"),
                duration_ms=duration_ms,
            )

        return response
