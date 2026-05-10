from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["workflows"])

ORCH = settings.orchestration_service_url


@router.api_route("/api/v1/scripts", methods=["GET", "POST"])
async def scripts_root(request: Request) -> Response:
    return await proxy_request(request, f"{ORCH}/api/v1/scripts")


@router.api_route("/api/v1/scripts/{path:path}", methods=["GET", "POST", "DELETE"])
async def scripts_proxy(path: str, request: Request) -> Response:
    return await proxy_request(request, f"{ORCH}/api/v1/scripts/{path}")


@router.api_route("/api/v1/executions", methods=["GET"])
async def executions_root(request: Request) -> Response:
    return await proxy_request(request, f"{ORCH}/api/v1/executions")


@router.api_route("/api/v1/workflows", methods=["GET", "POST"])
async def workflows_root(request: Request) -> Response:
    return await proxy_request(request, f"{ORCH}/api/v1/workflows")


@router.api_route("/api/v1/workflows/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def workflows_proxy(path: str, request: Request) -> Response:
    return await proxy_request(request, f"{ORCH}/api/v1/workflows/{path}")
