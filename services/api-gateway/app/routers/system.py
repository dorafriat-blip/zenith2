import os
from fastapi import APIRouter, Request
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["system"])

VERSION = os.environ.get("VERSION", "0.1.0")


@router.get("/api/v1/system/version")
async def version() -> dict:
    return {"version": VERSION, "service": "zenith"}


@router.get("/api/v1/system/health")
async def platform_health() -> dict:
    import httpx
    services = {
        "core": settings.core_service_url,
        "auth": settings.auth_service_url,
        "vault": settings.vault_service_url,
        "graph": settings.graph_service_url,
        "metrics": settings.metrics_service_url,
    }
    results = {}
    async with httpx.AsyncClient(timeout=3.0) as client:
        for name, url in services.items():
            try:
                resp = await client.get(f"{url}/health")
                results[name] = "ok" if resp.status_code == 200 else "degraded"
            except Exception:
                results[name] = "unreachable"

    overall = "ok" if all(v == "ok" for v in results.values()) else "degraded"
    return {"overall": overall, "services": results, "version": VERSION}


@router.api_route("/api/v1/system/upgrade/{path:path}", methods=["GET", "POST"])
async def upgrade_proxy(path: str, request: Request) -> Response:
    url = f"{settings.upgrade_service_url}/api/v1/upgrade/{path}"
    return await proxy_request(request, url)
