"""
Generic reverse proxy helper.
Forwards requests to upstream services, preserving headers and body.
"""
from __future__ import annotations

import httpx
import structlog
from fastapi import Request
from fastapi.responses import Response, StreamingResponse

logger = structlog.get_logger()


async def proxy_request(request: Request, upstream_url: str) -> Response:
    """Forward request to upstream, stream response back."""
    body = await request.body()
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length", "transfer-encoding")
    }
    if hasattr(request.state, "user_id"):
        headers["X-Zenith-User-Id"] = request.state.user_id
        headers["X-Zenith-Username"] = request.state.username
        headers["X-Zenith-Is-Admin"] = str(request.state.is_admin).lower()

    async with httpx.AsyncClient(timeout=60.0) as client:
        upstream_response = await client.request(
            method=request.method,
            url=upstream_url,
            headers=headers,
            content=body,
            params=dict(request.query_params),
        )

    return Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=dict(upstream_response.headers),
        media_type=upstream_response.headers.get("content-type"),
    )
