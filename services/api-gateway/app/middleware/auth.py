"""
JWT auth middleware.
Injects user context into request.state.
Public paths: /health, /api/v1/auth/login, /api/v1/auth/refresh, static assets.
"""
from __future__ import annotations

import jwt
import structlog
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from ..config import settings

logger = structlog.get_logger()

PUBLIC_PATHS = {
    "/health",
    "/api/v1/auth/login",
    "/api/v1/auth/refresh",
}

# WebSocket paths bypass header auth — session_id was created via authenticated POST
WS_PATH_PREFIX = "/api/v1/terminal/ws/"


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # SPA assets and non-API paths pass through — Vue Router handles auth client-side
        if not path.startswith("/api/"):
            return await call_next(request)

        # Allow public API paths without token
        if path in PUBLIC_PATHS:
            return await call_next(request)

        # WebSocket terminal paths — session_id was created via authenticated POST
        if path.startswith(WS_PATH_PREFIX):
            return await call_next(request)

        token = _extract_token(request)
        if not token:
            return JSONResponse({"detail": "Not authenticated"}, status_code=401)

        try:
            payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
            request.state.user_id = payload["sub"]
            request.state.username = payload.get("username", "")
            request.state.groups = payload.get("groups", [])
            request.state.is_admin = payload.get("is_admin", False)
        except jwt.ExpiredSignatureError:
            return JSONResponse({"detail": "Token expired"}, status_code=401)
        except jwt.InvalidTokenError as exc:
            return JSONResponse({"detail": f"Invalid token: {exc}"}, status_code=401)

        return await call_next(request)


def _extract_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    # WebSocket connections can't set Authorization header — accept token via query param
    token = request.query_params.get("token")
    if token:
        return token
    return request.cookies.get("zenith_token")
