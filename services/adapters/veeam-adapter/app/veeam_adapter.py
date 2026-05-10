"""Veeam backup adapter — polling-based."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EntityType, EntityStatus, EventType,
    report_active, report_degraded,
)
from .veeam_client import VeeamClient

logger = structlog.get_logger()


class VeeamReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: VeeamAdapter = self._adapter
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
            logger.info("veeam.reconcile_done", count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            logger.exception("veeam.reconcile_failed")
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class VeeamAdapter(BaseAdapter):
    def __init__(self, adapter_id: str, host: str, username: str, password: str,
                 nats_url: str, nats_password: str | None = None) -> None:
        super().__init__(adapter_id=adapter_id, name=f"veeam-{host}", adapter_type=AdapterType.VEEAM,
                         nats_url=nats_url, nats_password=nats_password, reconcile_interval=300)
        self._client = VeeamClient(host, username, password)
        self._adapter_uuid = uuid.UUID(adapter_id)

    def _create_reconciler(self, interval: int) -> VeeamReconciler:
        return VeeamReconciler(self, interval)

    async def connect(self) -> None:
        await self.circuit_breaker.call(self._client.connect)
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        entities = []

        # Build protected objects count per job
        job_object_count: dict[str, int] = {}
        try:
            obj_list = await self.circuit_breaker.call(self._client.get_backup_objects)
            for obj in obj_list:
                jid = obj.get("jobId", "")
                if jid:
                    job_object_count[jid] = job_object_count.get(jid, 0) + 1
        except Exception:
            pass

        # Backup jobs
        jobs = await self.circuit_breaker.call(self._client.get_jobs)
        for job in jobs:
            jid = job["id"]
            storage = job.get("storage", {})
            entities.append(BaseEntity(
                id=uuid.uuid5(uuid.NAMESPACE_DNS, f"veeam:{self._adapter_uuid}:job:{jid}"),
                type=EntityType.BACKUP_JOB,
                external_id=jid,
                source_adapter_id=self._adapter_uuid,
                name=job.get("name", jid),
                status=EntityStatus.ACTIVE if job.get("isEnabled") else EntityStatus.INACTIVE,
                metadata={
                    "job_type": job.get("type", ""),
                    "run_manually": job.get("schedule", {}).get("runManually", False),
                    "last_run_status": job.get("lastResult", ""),
                    "last_run_time": job.get("lastRun", ""),
                    "next_run_time": job.get("nextRun", ""),
                    "description": job.get("description", ""),
                    "protected_objects": job_object_count.get(jid, 0),
                    "backup_size_gb": round(storage.get("usedSpaceQuota", 0) / (1024**3), 2),
                    "repository": storage.get("backupRepositoryId", ""),
                },
                tags=["veeam", "backup"],
            ))

        # Restore points
        try:
            points = await self.circuit_breaker.call(self._client.get_restore_points)
            for rp in points:
                rp_id = rp.get("id", "")
                entities.append(BaseEntity(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"veeam:{self._adapter_uuid}:rp:{rp_id}"),
                    type=EntityType.RESTORE_POINT,
                    external_id=rp_id,
                    source_adapter_id=self._adapter_uuid,
                    name=rp.get("name", rp_id),
                    status=EntityStatus.ACTIVE,
                    metadata={
                        "creation_time": rp.get("creationTime", ""),
                        "backup_size_gb": round(rp.get("backupSize", 0) / (1024**3), 2),
                        "data_size_gb": round(rp.get("dataSize", 0) / (1024**3), 2),
                        "algorithm": rp.get("algorithm", ""),
                    },
                    tags=["veeam", "restore_point"],
                ))
        except Exception:
            logger.warning("veeam.restore_points_failed")

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            STATUS_MAP = {"Success": 0, "Warning": 1, "Failed": 2, "None": 3}
            job_status = self.metrics.entity_gauge("backup_job_status", "Backup job last run status (0=ok 1=warn 2=fail)", ["job", "adapter"])
            job_objects = self.metrics.entity_gauge("backup_job_protected_objects", "Protected object count per job", ["job", "adapter"])
            rp_size = self.metrics.entity_gauge("restore_point_size_gb", "Restore point backup size GB", ["restore_point", "adapter"])

            for e in entities:
                m = e.metadata
                n = e.name
                lbl = {"adapter": self.name}
                if e.type == "backup_job":
                    status_val = STATUS_MAP.get(m.get("last_run_status", "None"), 3)
                    job_status.labels(job=n, **lbl).set(status_val)
                    job_objects.labels(job=n, **lbl).set(m.get("protected_objects", 0))
                elif e.type == "restore_point":
                    rp_size.labels(restore_point=n, **lbl).set(m.get("backup_size_gb", 0))
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        try:
            if op.type == "backup.trigger":
                await self.circuit_breaker.call(self._client.trigger_job, str(op.target_entity_id))
            return OperationResult(operation_id=op.id, status=OperationStatus.COMPLETED)
        except Exception as exc:
            return OperationResult(operation_id=op.id, status=OperationStatus.FAILED, error_message=str(exc))

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        await self._client.disconnect()
        await super().shutdown()
