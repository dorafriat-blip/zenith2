import asyncio

import websockets
from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from ..proxy import proxy_request
from ..config import settings

router = APIRouter(tags=["terminal"])

TERMINAL_WS_BASE = settings.terminal_service_url.replace("http://", "ws://").replace("https://", "wss://")


@router.websocket("/api/v1/terminal/ws/{session_id}")
async def terminal_ws_proxy(ws: WebSocket, session_id: str) -> None:
    """Bidirectional WebSocket proxy: browser ↔ api-gateway ↔ terminal-service."""
    await ws.accept()
    upstream_url = f"{TERMINAL_WS_BASE}/api/v1/terminal/ws/{session_id}"

    try:
        async with websockets.connect(upstream_url) as upstream:

            async def browser_to_upstream():
                try:
                    while True:
                        data = await ws.receive_text()
                        await upstream.send(data)
                except (WebSocketDisconnect, Exception):
                    pass

            async def upstream_to_browser():
                try:
                    async for message in upstream:
                        await ws.send_text(message)
                except Exception:
                    pass

            done, pending = await asyncio.wait(
                [asyncio.create_task(browser_to_upstream()),
                 asyncio.create_task(upstream_to_browser())],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()

    except Exception:
        pass
    finally:
        try:
            await ws.close()
        except Exception:
            pass


@router.api_route("/api/v1/terminal/{path:path}", methods=["GET", "POST", "DELETE"])
async def terminal_http_proxy(path: str, request: Request) -> Response:
    url = f"{settings.terminal_service_url}/api/v1/terminal/{path}"
    return await proxy_request(request, url)
