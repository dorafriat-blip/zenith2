"""
WebSocket ↔ SSH bridge.
Each session is identified by a UUID. Sessions are tracked in Redis (TTL 8h).
asyncssh provides the SSH client (no system ssh binary required).
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone

import asyncssh
import redis.asyncio as aioredis
import structlog
from fastapi import WebSocket, WebSocketDisconnect

logger = structlog.get_logger()


class SSHSession:
    def __init__(self, session_id: str, user_id: str, hostname: str) -> None:
        self.session_id = session_id
        self.user_id = user_id
        self.hostname = hostname
        self.started_at = datetime.now(timezone.utc)
        self._conn: asyncssh.SSHClientConnection | None = None
        self._channel: asyncssh.SSHClientChannel | None = None
        self._recording: list[dict] = []

    async def connect(self, hostname: str, port: int, username: str, password: str | None = None,
                      private_key: str | None = None) -> None:
        opts: dict = {
            "host": hostname,
            "port": port,
            "username": username,
            "known_hosts": None,
        }
        # Auto-detect SSH private key stored as vault secret
        if password and password.strip().startswith("-----BEGIN"):
            private_key = password
            password = None

        if password:
            opts["password"] = password
            opts["preferred_auth"] = "password,keyboard-interactive"
        if private_key:
            opts["client_keys"] = [asyncssh.import_private_key(private_key)]
            opts["preferred_auth"] = "publickey"

        self._conn = await asyncssh.connect(**opts)
        logger.info("ssh_session.connected", session=self.session_id, host=hostname)

    async def bridge(self, ws: WebSocket) -> None:
        """Bridge WebSocket messages to SSH and back."""
        if not self._conn:
            await ws.send_text(json.dumps({"type": "error", "data": "Not connected"}))
            return

        async with self._conn.create_process(term_type="xterm-256color") as process:
            self._channel = process

            async def ws_to_ssh():
                try:
                    while True:
                        msg = await ws.receive_text()
                        data = json.loads(msg)
                        if data.get("type") == "input":
                            process.stdin.write(data["data"])
                        elif data.get("type") == "resize":
                            process.change_terminal_size(data["cols"], data["rows"])
                except (WebSocketDisconnect, Exception):
                    process.close()

            async def ssh_to_ws():
                try:
                    while True:
                        chunk = await process.stdout.read(4096)
                        if not chunk:
                            break
                        self._recording.append({"t": _ts(), "data": chunk})
                        await ws.send_text(json.dumps({"type": "output", "data": chunk}))
                except Exception:
                    pass

            await asyncio.gather(ws_to_ssh(), ssh_to_ws())

    async def disconnect(self) -> None:
        if self._conn:
            self._conn.close()
        logger.info("ssh_session.disconnected", session=self.session_id)

    def get_recording(self) -> list[dict]:
        return self._recording


def _ts() -> float:
    return datetime.now(timezone.utc).timestamp()


class SessionRegistry:
    def __init__(self, redis_client: aioredis.Redis) -> None:
        self._redis = redis_client
        self._active: dict[str, SSHSession] = {}

    def create_session(self, user_id: str, hostname: str) -> SSHSession:
        session_id = str(uuid.uuid4())
        session = SSHSession(session_id, user_id, hostname)
        self._active[session_id] = session
        return session

    def get_session(self, session_id: str) -> SSHSession | None:
        return self._active.get(session_id)

    def remove_session(self, session_id: str) -> None:
        self._active.pop(session_id, None)

    def list_sessions(self, user_id: str) -> list[dict]:
        return [
            {
                "session_id": s.session_id,
                "hostname": s.hostname,
                "started_at": s.started_at.isoformat(),
            }
            for s in self._active.values()
            if s.user_id == user_id
        ]


_registry: SessionRegistry | None = None


def get_registry() -> SessionRegistry:
    if _registry is None:
        raise RuntimeError("SessionRegistry not initialized")
    return _registry


def init_registry(redis_client: aioredis.Redis) -> None:
    global _registry
    _registry = SessionRegistry(redis_client)
