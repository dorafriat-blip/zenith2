"""Veeam Backup & Replication REST API client.

Version compatibility:
  VBR 11  → api_version="1.0-rev2"
  VBR 12  → api_version="1.2-rev1"
  VBR 13  → api_version="1.3-rev1"  (default)

Token endpoint is always /api/oauth2/token (outside /api/v1/).
All other endpoints live under /api/v1/.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()

_EXPIRY_BUFFER = 60  # seconds before expiry to proactively refresh

# Instant recovery path changed in VBR 13
_IR_PATH_V13 = "/restore/instantRecovery/vi/vm"        # VBR 13+
_IR_PATH_LEGACY = "/restores/instantRecovery/vSphere/vm"  # VBR 11/12


class VeeamClient:
    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        verify_ssl: bool = False,
        api_version: str = "1.3-rev1",
    ) -> None:
        self._host_base = f"https://{host}:9419"
        self._api_v1 = "/api/v1"
        self._username = username
        self._password = password
        self._verify = verify_ssl
        self._api_version = api_version
        self._client: httpx.AsyncClient | None = None
        self._token: str | None = None
        self._token_expires_at: datetime | None = None

    async def connect(self) -> None:
        # VBR can take >30s for list endpoints on busy servers; longer read timeout
        timeout = httpx.Timeout(connect=15.0, read=120.0, write=30.0, pool=15.0)
        self._client = httpx.AsyncClient(
            base_url=self._host_base,
            verify=self._verify,
            timeout=timeout,
            headers={"x-api-version": self._api_version},
        )
        await self._authenticate()
        logger.info("veeam.connected", host=self._host_base, api_version=self._api_version)

    async def _authenticate(self) -> None:
        resp = await self._client.post(
            "/api/oauth2/token",
            data={"grant_type": "password", "username": self._username, "password": self._password},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        expires_in = int(data.get("expires_in", 900))
        self._token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        self._client.headers.update({"Authorization": f"Bearer {self._token}"})

    async def _ensure_authed(self) -> None:
        if self._token_expires_at is None:
            return
        remaining = (self._token_expires_at - datetime.now(timezone.utc)).total_seconds()
        if remaining < _EXPIRY_BUFFER:
            logger.info("veeam.token_refresh")
            await self._authenticate()

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()

    # ── Inventory ─────────────────────────────────────────────────────────────

    async def get_jobs(self) -> list[dict]:
        await self._ensure_authed()
        resp = await self._client.get(f"{self._api_v1}/jobs")
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def get_restore_points(self) -> list[dict]:
        await self._ensure_authed()
        resp = await self._client.get(f"{self._api_v1}/restorePoints")
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def get_backup_objects(self) -> list[dict]:
        await self._ensure_authed()
        resp = await self._client.get(f"{self._api_v1}/backupObjects")
        resp.raise_for_status()
        return resp.json().get("data", [])

    async def get_job_includes(self, job_id: str) -> list[dict]:
        """Returns the list of source VMs included in a job (backup or replica).

        Each entry typically has `name` (source VM name), `objectId`, `type`.
        """
        try:
            await self._ensure_authed()
            resp = await self._client.get(f"{self._api_v1}/jobs/{job_id}/includes")
            if not resp.is_success:
                return []
            return resp.json().get("data", [])
        except Exception:
            return []

    async def get_replica_sessions(self, job_id: str, limit: int = 50) -> list[dict]:
        """Return ReplicaJob sessions for a given replica job, newest first.

        Each successful session's endTime is the moment the replica restore
        point was committed (real RPO time).
        """
        try:
            await self._ensure_authed()
            resp = await self._client.get(
                f"{self._api_v1}/sessions",
                params={"jobIdFilter": job_id, "limit": limit},
            )
            if not resp.is_success:
                return []
            data = resp.json().get("data", [])
            # Keep only ReplicaJob sessions
            return [s for s in data if (s.get("sessionType") or "") == "ReplicaJob"]
        except Exception:
            return []

    async def get_replica_restore_points(self, replica_id: str) -> list[dict]:
        """Return historical restore points for a specific replica."""
        try:
            await self._ensure_authed()
            resp = await self._client.get(f"{self._api_v1}/replicas/{replica_id}/restorePoints", params={"limit": 200})
            if not resp.is_success:
                return []
            return resp.json().get("data", [])
        except Exception:
            return []

    async def get_replicas(self) -> list[dict]:
        """Best-effort — list of replicated VMs. Tries multiple paths across VBR versions.

        VBR 12/13: GET /api/v1/replicas        — paginated list of replicated VMs
        VBR 11:   GET /api/v1/replicas/state   — older shape
        Fallback: GET /api/v1/restorePoints?nameFilter= (filtered by replica jobs)
        """
        await self._ensure_authed()
        for path in (f"{self._api_v1}/replicas",
                     f"{self._api_v1}/replicas/state"):
            try:
                resp = await self._client.get(path, params={"limit": 500})
                if not resp.is_success:
                    logger.warning("veeam.replicas_endpoint_status", path=path, status=resp.status_code)
                    continue
                data = resp.json().get("data", [])
                logger.info("veeam.replicas_fetched", path=path, count=len(data))
                if data:
                    return data
            except Exception as exc:
                logger.warning("veeam.replicas_endpoint_error", path=path, error=str(exc))
        return []

    async def get_repositories(self) -> list[dict]:
        """Best-effort — returns [] on any error, never raises."""
        try:
            await self._ensure_authed()
            resp = await self._client.get(f"{self._api_v1}/backupInfrastructure/repositories")
            if not resp.is_success:
                return []
            return resp.json().get("data", [])
        except Exception:
            return []

    async def get_sessions(self, job_id: str | None = None, limit: int = 5) -> list[dict]:
        await self._ensure_authed()
        params: dict[str, Any] = {"limit": limit}
        if job_id:
            params["jobId"] = job_id
        resp = await self._client.get(f"{self._api_v1}/sessions", params=params)
        resp.raise_for_status()
        return resp.json().get("data", [])

    # ── Operations ────────────────────────────────────────────────────────────

    async def trigger_job(self, job_id: str) -> dict:
        await self._ensure_authed()
        resp = await self._client.post(f"{self._api_v1}/jobs/{job_id}/start")
        resp.raise_for_status()
        return resp.json() if resp.content else {}

    async def stop_job(self, job_id: str) -> dict:
        await self._ensure_authed()
        resp = await self._client.post(f"{self._api_v1}/jobs/{job_id}/stop")
        if resp.status_code == 405:
            # VBR 11 / some builds: stop by deleting the running session
            return await self._stop_via_session(job_id)
        resp.raise_for_status()
        return resp.json() if resp.content else {}

    async def _stop_via_session(self, job_id: str) -> dict:
        sessions = await self.get_sessions(job_id=job_id, limit=10)
        for session in sessions:
            if session.get("state") in ("Running", "InProgress", "Starting"):
                sid = session["id"]
                r = await self._client.delete(f"{self._api_v1}/sessions/{sid}")
                r.raise_for_status()
                return r.json() if r.content else {}
        return {}  # no running session — already stopped

    async def get_restore_points_for_vm(self, vm_name: str) -> list[dict]:
        """Filter restore points by VM name (nameFilter param)."""
        await self._ensure_authed()
        resp = await self._client.get(
            f"{self._api_v1}/restorePoints",
            params={"nameFilter": vm_name, "limit": 50},
        )
        if not resp.is_success:
            return []
        return resp.json().get("data", [])

    async def start_vm_failover(self, restore_point_id: str, vm_name: str) -> dict:
        """Trigger failover of a VM replica to a specific restore point."""
        await self._ensure_authed()
        body = {
            "objectRestorePointId": restore_point_id,
            "restoredVmName": vm_name,
        }
        resp = await self._client.post(f"{self._api_v1}{_IR_PATH_V13}", json=body)
        if resp.status_code in (404, 405):
            resp = await self._client.post(f"{self._api_v1}{_IR_PATH_LEGACY}", json=body)
        resp.raise_for_status()
        return resp.json()

    async def start_instant_recovery(
        self,
        restore_point_id: str,
        vm_name: str,
        datastore_id: str | None = None,
        folder_id: str | None = None,
        resource_pool_id: str | None = None,
    ) -> dict:
        await self._ensure_authed()
        body: dict[str, Any] = {
            "objectRestorePointId": restore_point_id,
            "restoredVmName": vm_name,
        }
        if datastore_id:
            body["restoredDatastoreId"] = datastore_id
        if folder_id:
            body["restoredFolderId"] = folder_id
        if resource_pool_id:
            body["restoredResourcePoolId"] = resource_pool_id

        # Try VBR 13 path first, fall back to VBR 11/12 path on 404/405
        resp = await self._client.post(f"{self._api_v1}{_IR_PATH_V13}", json=body)
        if resp.status_code in (404, 405):
            resp = await self._client.post(f"{self._api_v1}{_IR_PATH_LEGACY}", json=body)
        resp.raise_for_status()
        return resp.json()
