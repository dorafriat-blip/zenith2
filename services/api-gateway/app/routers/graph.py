from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["graph"])


@router.api_route("/api/v1/graph/{path:path}", methods=["GET", "POST"])
async def graph_proxy(path: str, request: Request) -> Response:
    url = f"{settings.graph_service_url}/api/v1/graph/{path}"
    return await proxy_request(request, url)
