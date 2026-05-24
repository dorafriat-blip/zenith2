"""Veeam backup adapter — polling-based."""
from __future__ import annotations

import uuid
from typing import Any

import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EntityType, EntityStatus, EventType,
    report_active, report_degraded,
)
from .veeam_client import VeeamClient

logger = structlog.get_logger()

# Map Veeam lastResult → EntityStatus
_RESULT_STATUS: dict[str, EntityStatus] = {
    "Success": EntityStatus.ACTIVE,
    "Warning": EntityStatus.ACTIVE,
    "Failed":  EntityStatus.ERROR,
    "None":    EntityStatus.UNKNOWN,
    "":        EntityStatus.UNKNOWN,
}


def _job_status(job: dict) -> EntityStatus:
    if not job.get("isEnabled", True):
        return EntityStatus.INACTIVE
    return _RESULT_STATUS.get(job.get("lastResult", ""), EntityStatus.UNKNOWN)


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
                 nats_url: str, nats_password: str | None = None,
                 api_version: str = "1.3-rev1") -> None:
        super().__init__(adapter_id=adapter_id, name=f"veeam-{host}", adapter_type=AdapterType.VEEAM,
                         nats_url=nats_url, nats_password=nats_password, reconcile_interval=300)
        self._client = VeeamClient(host, username, password, api_version=api_version)
        self._adapter_uuid = uuid.UUID(adapter_id)

    def _create_reconciler(self, interval: int) -> VeeamReconciler:
        return VeeamReconciler(self, interval)

    async def connect(self) -> None:
        await self.circuit_breaker.call(self._client.connect)
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        entities = []

        # Backup objects per job — names + counts (for protected_vm_names + protected_objects metric)
        job_object_count: dict[str, int] = {}
        job_object_names: dict[str, list[str]] = {}
        try:
            for obj in await self.circuit_breaker.call(self._client.get_backup_objects):
                jid = obj.get("jobId", "")
                if not jid:
                    continue
                job_object_count[jid] = job_object_count.get(jid, 0) + 1
                name = obj.get("name") or obj.get("objectName") or ""
                if name:
                    job_object_names.setdefault(jid, []).append(name)
        except Exception:
            pass

        # Replicated VMs — VBR /replicas/state returns one row per replicated VM
        # Index by jobId (so we can attach protected_vm_names to the replica job)
        # and also by jobName (some VBR versions only return job name, not id)
        replica_names_by_jobid: dict[str, list[str]] = {}
        replica_names_by_jobname: dict[str, list[str]] = {}
        for r in await self._client.get_replicas():
            vm_name = r.get("vmName") or r.get("name") or ""
            if not vm_name:
                continue
            jid = r.get("jobId") or r.get("originJobId") or ""
            jname = r.get("jobName") or r.get("originJobName") or ""
            if jid:
                replica_names_by_jobid.setdefault(jid, []).append(vm_name)
            if jname:
                replica_names_by_jobname.setdefault(jname, []).append(vm_name)

        # Repository capacity index — direct call (already returns [] on error, never raises)
        repo_capacity: dict[str, float] = {}
        repo_free: dict[str, float] = {}
        for repo in await self._client.get_repositories():
            rid = repo.get("id", "")
            if rid:
                repo_capacity[rid] = round(repo.get("capacityGB", 0), 2)
                repo_free[rid] = round(repo.get("freeSpaceGB", 0), 2)

        # Backup jobs
        jobs = await self.circuit_breaker.call(self._client.get_jobs)
        for job in jobs:
            jid = job["id"]
            jname = job.get("name", jid)
            jtype = job.get("type", "")
            storage = job.get("storage", {})
            repo_id = storage.get("backupRepositoryId", "")

            # Choose name source: replicas/state for replica jobs, backupObjects for backup jobs
            is_replica = "replica" in jtype.lower()
            if is_replica:
                protected_names = replica_names_by_jobid.get(jid) or replica_names_by_jobname.get(jname) or []
            else:
                protected_names = job_object_names.get(jid, [])
            protected_count = len(protected_names) or job_object_count.get(jid, 0)

            entities.append(BaseEntity(
                id=uuid.uuid5(uuid.NAMESPACE_DNS, f"veeam:{self._adapter_uuid}:job:{jid}"),
                type=EntityType.BACKUP_JOB,
                external_id=jid,
                source_adapter_id=self._adapter_uuid,
                name=jname,
                status=_job_status(job),
                metadata={
                    "job_type": jtype,
                    "is_enabled": job.get("isEnabled", True),
                    "run_manually": job.get("schedule", {}).get("runManually", False),
                    "last_run_status": job.get("lastResult", ""),
                    "last_run_time": job.get("lastRun", ""),
                    "next_run_time": job.get("nextRun", ""),
                    "description": job.get("description", ""),
                    "protected_objects": protected_count,
                    "protected_vm_names": protected_names,
                    "backup_size_gb": round(storage.get("usedSpaceQuota", 0) / (1024 ** 3), 2),
                    "repository_id": repo_id,
                    "repository_capacity_gb": repo_capacity.get(repo_id),
                    "repository_free_gb": repo_free.get(repo_id),
                },
                tags=["veeam", "replica" if is_replica else "backup"],
            ))

        # Restore points
        try:
            for rp in await self.circuit_breaker.call(self._client.get_restore_points):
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
                        "backup_size_gb": round(rp.get("backupSize", 0) / (1024 ** 3), 2),
                        "data_size_gb": round(rp.get("dataSize", 0) / (1024 ** 3), 2),
                        "algorithm": rp.get("algorithm", ""),
                        "object_name": rp.get("name", ""),
                    },
                    tags=["veeam", "restore_point"],
                ))
        except Exception:
            logger.warning("veeam.restore_points_failed")

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            STATUS_MAP = {"Success": 0, "Warning": 1, "Failed": 2, "None": 3, "": 3}
            job_status_g = self.metrics.entity_gauge(
                "backup_job_status", "Backup job last run status (0=ok 1=warn 2=fail 3=never)", ["job", "adapter"]
            )
            job_objects_g = self.metrics.entity_gauge(
                "backup_job_protected_objects", "Protected object count per job", ["job", "adapter"]
            )
            rp_size_g = self.metrics.entity_gauge(
                "restore_point_size_gb", "Restore point backup size GB", ["restore_point", "adapter"]
            )
            repo_free_g = self.metrics.entity_gauge(
                "backup_repository_free_gb", "Repository free space GB", ["repository", "adapter"]
            )

            seen_repos: set[str] = set()
            for e in entities:
                m = e.metadata
                n = e.name
                lbl = {"adapter": self.name}
                if e.type == "backup_job":
                    job_status_g.labels(job=n, **lbl).set(STATUS_MAP.get(m.get("last_run_status", ""), 3))
                    job_objects_g.labels(job=n, **lbl).set(m.get("protected_objects", 0))
                    repo_id = m.get("repository_id", "")
                    free = m.get("repository_free_gb")
                    if repo_id and free is not None and repo_id not in seen_repos:
                        repo_free_g.labels(repository=repo_id, **lbl).set(free)
                        seen_repos.add(repo_id)
                elif e.type == "restore_point":
                    rp_size_g.labels(restore_point=n, **lbl).set(m.get("backup_size_gb", 0))
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        veeam_id = op.parameters.get("source_id") or op.parameters.get("veeam_id") or str(op.target_entity_id)
        try:
            if op.type == "backup.trigger":
                await self.circuit_breaker.call(self._client.trigger_job, veeam_id)

            elif op.type == "backup.stop":
                await self.circuit_breaker.call(self._client.stop_job, veeam_id)

            elif op.type == "backup.start_failover":
                vm_name = op.parameters.get("vm_name", "")
                if not vm_name:
                    return OperationResult(
                        operation_id=op.id,
                        status=OperationStatus.FAILED,
                        error_message="vm_name required for failover",
                    )
                await self.circuit_breaker.call(
                    self._client.start_vm_failover, veeam_id, vm_name
                )

            elif op.type == "backup.instant_recovery":
                vm_name = op.parameters.get("vm_name", "")
                if not vm_name:
                    return OperationResult(
                        operation_id=op.id,
                        status=OperationStatus.FAILED,
                        error_message="vm_name parameter is required for instant recovery",
                    )
                await self.circuit_breaker.call(
                    self._client.start_instant_recovery,
                    veeam_id,
                    vm_name,
                    op.parameters.get("datastore_id"),
                    op.parameters.get("folder_id"),
                    op.parameters.get("resource_pool_id"),
                )

            else:
                return OperationResult(
                    operation_id=op.id,
                    status=OperationStatus.FAILED,
                    error_message=f"Unsupported operation: {op.type}",
                )

            duration = int((time.monotonic() - start) * 1000)
            self.metrics.operation_total.labels(operation_type=op.type, status="success").inc()
            return OperationResult(
                operation_id=op.id,
                status=OperationStatus.COMPLETED,
                result={"message": "Operation accepted"},
                duration_ms=duration,
            )
        except Exception as exc:
            self.metrics.operation_total.labels(operation_type=op.type, status="failed").inc()
            return OperationResult(
                operation_id=op.id,
                status=OperationStatus.FAILED,
                error_message=str(exc),
            )

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        await self._client.disconnect()
        await super().shutdown()
