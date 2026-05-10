from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["metrics"])


@router.api_route("/api/v1/metrics/{path:path}", methods=["GET", "POST"])
async def metrics_proxy(path: str, request: Request) -> Response:
    url = f"{settings.metrics_service_url}/api/v1/metrics/{path}"
    return await proxy_request(request, url)
