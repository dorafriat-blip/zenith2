"""Commvault adapter — polling via Commvault REST API (v4)."""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EntityType, EntityStatus, EventType,
    report_active, report_degraded,
)

logger = structlog.get_logger()

_TOKEN_TTL = 1200  # re-authenticate every 20 min (Commvault default session = 30 min)

# Map Commvault job status strings → EntityStatus
_JOB_STATUS: dict[str, EntityStatus] = {
    "Completed": EntityStatus.ACTIVE,
    "Running": EntityStatus.ACTIVE,
    "Waiting": EntityStatus.ACTIVE,
    "Failed": EntityStatus.ERROR,
    "Killed": EntityStatus.ERROR,
    "Completed w/ one or more errors": EntityStatus.ERROR,
}


class CommvaultReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: CommvaultAdapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                etype = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                if cached is None or cached.status != entity.status:
                    await adapter.event_publisher.publish_entity_event(etype, entity)
                adapter._entity_cache[entity.external_id] = entity
            adapter.metrics.inventory_total.labels(entity_type="backup_job").set(
                sum(1 for e in entities if e.type == "backup_job")
            )
            adapter.metrics.inventory_total.labels(entity_type="restore_point").set(
                sum(1 for e in entities if e.type == "restore_point")
            )
            adapter._update_entity_metrics(entities)
            logger.info("commvault.reconcile_done", count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            logger.exception("commvault.reconcile_failed")
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class CommvaultAdapter(BaseAdapter):
    def __init__(self, adapter_id: str, host: str, username: str, password: str,
                 nats_url: str, nats_password: str | None = None) -> None:
        super().__init__(
            adapter_id=adapter_id, name=f"commvault-{host}",
            adapter_type=AdapterType.COMMVAULT, nats_url=nats_url,
            nats_password=nats_password, reconcile_interval=600,
        )
        self._base = f"https://{host}/commandcenter/api"
        self._username = username
        self._password = password
        self._token: str | None = None
        self._token_expires_at: float = 0.0
        self._client: httpx.AsyncClient | None = None
        self._adapter_uuid = uuid.UUID(adapter_id)

    def _create_reconciler(self, interval: int) -> CommvaultReconciler:
        return CommvaultReconciler(self, interval)

    async def connect(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self._base,
            verify=False,
            timeout=30.0,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )
        await self._authenticate()
        logger.info("commvault.connected", host=self._base)
        await report_active(str(self._adapter_uuid))

    async def _authenticate(self) -> None:
        resp = await self._client.post(
            "/Login",
            json={"username": self._username, "password": self._password},
        )
        resp.raise_for_status()
        self._token = resp.json().get("token", "")
        self._token_expires_at = time.monotonic() + _TOKEN_TTL
        self._client.headers.update({"Authtoken": self._token})

    async def _ensure_authed(self) -> None:
        if time.monotonic() >= self._token_expires_at:
            logger.info("commvault.token_refresh")
            await self._authenticate()

    async def _get(self, path: str, **kwargs) -> httpx.Response:
        await self._ensure_authed()
        resp = await self._client.get(path, **kwargs)
        if resp.status_code == 401:
            await self._authenticate()
            resp = await self._client.get(path, **kwargs)
        return resp

    async def _post(self, path: str, **kwargs) -> httpx.Response:
        await self._ensure_authed()
        resp = await self._client.post(path, **kwargs)
        if resp.status_code == 401:
            await self._authenticate()
            resp = await self._client.post(path, **kwargs)
        return resp

    async def collect_inventory(self) -> list[BaseEntity]:
        entities = []

        # Subclients → BACKUP_JOB (subclients are the atomic backup units in Commvault)
        try:
            resp = await self.circuit_breaker.call(self._get, "/Subclient")
            resp.raise_for_status()
            for sc in resp.json().get("subClientProperties", []):
                sce = sc.get("subClientEntity", {})
                sc_id = str(sce.get("subclientId", ""))
                if not sc_id:
                    continue
                last_job_status = sc.get("commonProperties", {}).get("lastBackupJobInfo", {}).get("status", "")
                ext_id = f"subclient:{sc_id}"
                entities.append(BaseEntity(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"commvault:{self._adapter_uuid}:{ext_id}"),
                    type=EntityType.BACKUP_JOB,
                    external_id=ext_id,
                    source_adapter_id=self._adapter_uuid,
                    name=sce.get("subclientName", sc_id),
                    status=_JOB_STATUS.get(last_job_status, EntityStatus.UNKNOWN),
                    metadata={
                        "client": sce.get("clientName", ""),
                        "backupset": sce.get("backupsetName", ""),
                        "backupset_id": str(sce.get("backupsetId", "")),
                        "is_default": sce.get("isDefaultSubclient", False),
                        "last_job_status": last_job_status,
                        "app_name": sce.get("appName", ""),
                    },
                    tags=["commvault", "backup"],
                ))
        except Exception:
            logger.warning("commvault.fetch_subclients_failed")

        # Recent backup jobs → RESTORE_POINT (completed backup jobs = usable restore points)
        try:
            resp = await self.circuit_breaker.call(
                self._get, "/Job",
                params={"jobFilter": "Backup", "completionStatus": "Completed", "limit": 100},
            )
            resp.raise_for_status()
            for job in resp.json().get("jobs", []):
                jd = job.get("jobSummary", {})
                job_id = str(jd.get("jobId", ""))
                if not job_id:
                    continue
                ext_id = f"job:{job_id}"
                entities.append(BaseEntity(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"commvault:{self._adapter_uuid}:{ext_id}"),
                    type=EntityType.RESTORE_POINT,
                    external_id=ext_id,
                    source_adapter_id=self._adapter_uuid,
                    name=f"Backup {job_id} — {jd.get('subclientName', '')}",
                    status=_JOB_STATUS.get(jd.get("status", ""), EntityStatus.UNKNOWN),
                    metadata={
                        "client": jd.get("clientName", ""),
                        "subclient": jd.get("subclientName", ""),
                        "backupset": jd.get("backupsetName", ""),
                        "backup_type": jd.get("backupLevelName", ""),
                        "start_time": jd.get("jobStartTime", ""),
                        "end_time": jd.get("jobEndTime", ""),
                        "size_gb": round(jd.get("sizeOfApplication", 0) / (1024 ** 3), 2),
                        "status": jd.get("status", ""),
                    },
                    tags=["commvault", "restore_point"],
                ))
        except Exception:
            logger.warning("commvault.fetch_jobs_failed")

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            sc_status = self.metrics.entity_gauge(
                "commvault_subclient_last_status", "Commvault subclient last backup status (0=ok 1=fail)",
                ["subclient", "adapter"],
            )
            rp_size = self.metrics.entity_gauge(
                "commvault_restore_point_size_gb", "Commvault backup job data size GB",
                ["job", "adapter"],
            )
            for e in entities:
                lbl = {"adapter": self.name}
                if e.type == "backup_job":
                    is_err = 1 if e.status == "error" else 0
                    sc_status.labels(subclient=e.name, **lbl).set(is_err)
                elif e.type == "restore_point":
                    rp_size.labels(job=e.name, **lbl).set(e.metadata.get("size_gb", 0))
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        t0 = time.monotonic()
        source_id = op.parameters.get("source_id", "")

        try:
            if op.type == "backup.trigger":
                # source_id format: "subclient:{id}"
                sc_id = source_id.removeprefix("subclient:")
                if not sc_id or sc_id == source_id:
                    return OperationResult(
                        operation_id=op.id, status=OperationStatus.FAILED,
                        error_message=f"Cannot parse subclient ID from source_id: {source_id!r}",
                    )
                backup_level = op.parameters.get("backup_level", "Incremental")
                resp = await self.circuit_breaker.call(
                    self._post,
                    f"/Subclient/{sc_id}/action/backup",
                    params={"backupLevel": backup_level},
                )
                resp.raise_for_status()

            else:
                return OperationResult(
                    operation_id=op.id, status=OperationStatus.FAILED,
                    error_message=f"Unsupported operation: {op.type}",
                )

            duration = int((time.monotonic() - t0) * 1000)
            self.metrics.operation_total.labels(operation_type=op.type, status="success").inc()
            return OperationResult(
                operation_id=op.id, status=OperationStatus.COMPLETED,
                result={"message": "Backup job queued"}, duration_ms=duration,
            )
        except Exception as exc:
            self.metrics.operation_total.labels(operation_type=op.type, status="failed").inc()
            return OperationResult(
                operation_id=op.id, status=OperationStatus.FAILED, error_message=str(exc)
            )

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        if self._client:
            try:
                await self._client.post("/Logout")
            except Exception:
                pass
            await self._client.aclose()
        await super().shutdown()
