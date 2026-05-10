"""Veeam Backup & Replication REST API client (v11+)."""
from __future__ import annotations

import httpx
import structlog

logger = structlog.get_logger()


class VeeamClient:
    def __init__(self, host: str, username: str, password: str, verify_ssl: bool = False) -> None:
        self._base = f"https://{host}:9419/api/v1"
        self._auth = (username, password)
        self._verify = verify_ssl
        self._client: httpx.AsyncClient | None = None
        self._token: str | None = None

    async def connect(self) -> None:
        self._client = httpx.AsyncClient(base_url=self._base, verify=self._verify, timeout=30.0)
        resp = await self._client.post("/token", data={
            "grant_type": "password",
            "username": self._auth[0],
            "password": self._auth[1],
        }, headers={"Content-Type": "application/x-www-form-urlencoded", "x-api-version": "1.1-rev2"})
        resp.raise_for_status()
        self._token = resp.json()["access_token"]
        self._client.headers.update({"Authorization": f"Bearer {self._token}", "x-api-version": "1.1-rev2"})
        logger.info("veeam.connected", host=self._base)

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()

    async def get_jobs(self) -> list[dict]:
        resp = await self._client.get("/jobs")
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def get_restore_points(self) -> list[dict]:
        resp = await self._client.get("/restorePoints")
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def get_backup_objects(self) -> list[dict]:
        resp = await self._client.get("/backupObjects")
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def trigger_job(self, job_id: str) -> dict:
        resp = await self._client.post(f"/jobs/{job_id}/start")
        resp.raise_for_status()
        return resp.json()
