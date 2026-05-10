from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["auth"])


@router.api_route("/api/v1/auth/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def auth_proxy(path: str, request: Request) -> Response:
    url = f"{settings.auth_service_url}/auth/{path}"
    return await proxy_request(request, url)


@router.api_route("/api/v1/rbac/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def rbac_proxy(path: str, request: Request) -> Response:
    url = f"{settings.auth_service_url}/auth/rbac/{path}"
    return await proxy_request(request, url)
