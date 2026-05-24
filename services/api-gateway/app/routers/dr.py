from fastapi import APIRouter, Request
from fastapi.responses import Response, StreamingResponse
from ..proxy import proxy_request
from ..config import settings
import httpx

router = APIRouter(tags=["dr"])


@router.api_route("/api/v1/dr/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def dr_proxy(path: str, request: Request) -> Response:
    # SSE stream — must not buffer
    if path.endswith("/stream"):
        upstream = f"{settings.dr_service_url}/api/v1/dr/{path}"
        headers = {
            k: v for k, v in request.headers.items()
            if k.lower() not in ("host", "content-length", "transfer-encoding")
        }
        async def event_stream():
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream("GET", upstream, headers=headers) as resp:
                    async for chunk in resp.aiter_bytes():
                        yield chunk
        return StreamingResponse(event_stream(), media_type="text/event-stream",
                                  headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    url = f"{settings.dr_service_url}/api/v1/dr/{path}"
    return await proxy_request(request, url)
