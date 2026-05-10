from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["secrets"])


@router.api_route("/api/v1/secrets/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def secrets_proxy(path: str, request: Request) -> Response:
    url = f"{settings.vault_service_url}/secrets/{path}"
    return await proxy_request(request, url)


@router.api_route("/api/v1/secrets", methods=["GET", "POST"])
async def secrets_root_proxy(request: Request) -> Response:
    url = f"{settings.vault_service_url}/secrets"
    return await proxy_request(request, url)
