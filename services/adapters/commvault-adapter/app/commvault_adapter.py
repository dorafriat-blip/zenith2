"""Commvault adapter — polling via Commvault REST API."""
from __future__ import annotations

import uuid
from typing import Any

import httpx
import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EntityType, EntityStatus, EventType,
    report_active, report_degraded,
)

logger = structlog.get_logger()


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
        self._auth = (username, password)
        self._token: str | None = None
        self._adapter_uuid = uuid.UUID(adapter_id)

    def _create_reconciler(self, interval: int) -> CommvaultReconciler:
        return CommvaultReconciler(self, interval)

    async def connect(self) -> None:
        async with httpx.AsyncClient(verify=False, timeout=30.0) as client:
            resp = await client.post(
                f"{self._base}/Login",
                json={"username": self._auth[0], "password": self._auth[1]},
                headers={"Accept": "application/json"},
            )
            resp.raise_for_status()
            self._token = resp.json().get("token")
        logger.info("commvault.connected", host=self._base)
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        entities = []
        headers = {"Authtoken": self._token or "", "Accept": "application/json"}
        async with httpx.AsyncClient(verify=False, timeout=30.0) as client:
            try:
                resp = await client.get(f"{self._base}/Backupset", headers=headers)
                for bs in resp.json().get("backupsetProperties", []):
                    bs_data = bs.get("backupSet", {})
                    bs_id = str(bs_data.get("backupsetId", ""))
                    entities.append(BaseEntity(
                        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"commvault:{self._adapter_uuid}:backupset:{bs_id}"),
                        type=EntityType.BACKUP_JOB,
                        external_id=f"backupset:{bs_id}",
                        source_adapter_id=self._adapter_uuid,
                        name=bs_data.get("backupsetName", bs_id),
                        status=EntityStatus.ACTIVE,
                        metadata={
                            "client": bs_data.get("clientName", ""),
                            "client_id": str(bs_data.get("clientId", "")),
                            "is_default": bs_data.get("isDefaultBackupset", False),
                            "app_id": str(bs.get("appTypeId", "")),
                        },
                        tags=["commvault", "backup"],
                    ))
            except Exception as exc:
                logger.warning("commvault.fetch_failed", error=str(exc))

            # Restore points via job history
            try:
                resp = await client.get(f"{self._base}/Job?jobFilter=Restore", headers=headers)
                for job in resp.json().get("jobs", []):
                    jd = job.get("jobSummary", {})
                    job_id = str(jd.get("jobId", ""))
                    entities.append(BaseEntity(
                        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"commvault:{self._adapter_uuid}:job:{job_id}"),
                        type=EntityType.RESTORE_POINT,
                        external_id=f"job:{job_id}",
                        source_adapter_id=self._adapter_uuid,
                        name=f"Restore Job {job_id}",
                        status=EntityStatus.ACTIVE if jd.get("status") == "Completed" else EntityStatus.UNKNOWN,
                        metadata={
                            "client": jd.get("clientName", ""),
                            "subclient": jd.get("subclientName", ""),
                            "start_time": jd.get("jobStartTime", ""),
                            "end_time": jd.get("jobEndTime", ""),
                            "size_gb": round(jd.get("sizeOfApplication", 0) / (1024**3), 2),
                        },
                        tags=["commvault", "restore_point"],
                    ))
            except Exception as exc:
                logger.warning("commvault.restore_points_failed", error=str(exc))

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            job_size = self.metrics.entity_gauge("commvault_restore_size_gb", "Commvault restore job data size GB", ["job", "adapter"])
            backup_count = self.metrics.entity_gauge("commvault_backup_jobs_total", "Total Commvault backup sets", ["adapter"])
            backup_count.labels(adapter=self.name).set(sum(1 for e in entities if e.type == "backup_job"))
            for e in entities:
                if e.type == "restore_point":
                    job_size.labels(job=e.name, adapter=self.name).set(e.metadata.get("size_gb", 0))
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        return OperationResult(
            operation_id=op.id, status=OperationStatus.FAILED, error_message="Not implemented"
        )

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError
