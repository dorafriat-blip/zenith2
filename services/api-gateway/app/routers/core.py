"""
Proxy routes for core-service: inventory, adapters, operations.
"""
from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["core"])


@router.api_route("/api/v1/inventory/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def inventory_proxy(path: str, request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/inventory/{path}"
    return await proxy_request(request, url)


@router.api_route("/api/v1/adapters/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def adapters_proxy(path: str, request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/adapters/{path}"
    return await proxy_request(request, url)


@router.api_route("/api/v1/adapters", methods=["GET", "POST"])
async def adapters_root_proxy(request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/adapters"
    return await proxy_request(request, url)


@router.api_route("/api/v1/inventory", methods=["GET"])
async def inventory_root_proxy(request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/inventory"
    return await proxy_request(request, url)


@router.api_route("/api/v1/operations/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def operations_proxy(path: str, request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/operations/{path}"
    return await proxy_request(request, url)


@router.api_route("/api/v1/operations", methods=["GET", "POST"])
async def operations_root_proxy(request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/operations"
    return await proxy_request(request, url)


@router.api_route("/api/v1/alerts/{path:path}", methods=["GET"])
async def alerts_proxy(path: str, request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/alerts/{path}"
    return await proxy_request(request, url)


@router.api_route("/api/v1/alerts", methods=["GET"])
async def alerts_root_proxy(request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/alerts"
    return await proxy_request(request, url)


@router.api_route("/api/v1/audit", methods=["GET"])
async def audit_root_proxy(request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/audit"
    return await proxy_request(request, url)


@router.api_route("/api/v1/audit/{path:path}", methods=["GET", "POST"])
async def audit_path_proxy(path: str, request: Request) -> Response:
    url = f"{settings.core_service_url}/api/v1/audit/{path}"
    return await proxy_request(request, url)
