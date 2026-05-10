"""Kasten K10 adapter — polling via K10 REST API."""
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


class K10Reconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: K10Adapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                etype = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                if cached is None or cached.status != entity.status:
                    await adapter.event_publisher.publish_entity_event(etype, entity)
                adapter._entity_cache[entity.external_id] = entity
            adapter._update_entity_metrics(entities)
            logger.info("k10.reconcile_done", count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            logger.exception("k10.reconcile_failed")
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class K10Adapter(BaseAdapter):
    def __init__(self, adapter_id: str, endpoint: str, token: str,
                 nats_url: str, nats_password: str | None = None) -> None:
        super().__init__(
            adapter_id=adapter_id, name=f"k10-{adapter_id[:8]}",
            adapter_type=AdapterType.K10, nats_url=nats_url,
            nats_password=nats_password, reconcile_interval=300,
        )
        self._endpoint = endpoint.rstrip("/")
        self._token = token
        self._adapter_uuid = uuid.UUID(adapter_id)

    def _create_reconciler(self, interval: int) -> K10Reconciler:
        return K10Reconciler(self, interval)

    async def connect(self) -> None:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self._endpoint}/v0/policies",
                headers={"Authorization": f"Bearer {self._token}"},
            )
            resp.raise_for_status()
        logger.info("k10.connected", endpoint=self._endpoint)
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        entities = []
        headers = {"Authorization": f"Bearer {self._token}"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.get(f"{self._endpoint}/v0/policies", headers=headers)
                for policy in resp.json().get("policies", []):
                    meta = policy.get("metadata", {})
                    policy_id = meta.get("uid", meta.get("name", ""))
                    spec = policy.get("spec", {})
                    entities.append(BaseEntity(
                        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k10:{self._adapter_uuid}:policy:{policy_id}"),
                        type=EntityType.BACKUP_JOB,
                        external_id=f"policy:{policy_id}",
                        source_adapter_id=self._adapter_uuid,
                        name=meta.get("name", policy_id),
                        status=EntityStatus.ACTIVE,
                        metadata={
                            "namespace": meta.get("namespace", "kasten-io"),
                            "frequency": spec.get("frequency", ""),
                            "retention": spec.get("retention", {}),
                            "selector": spec.get("selector", {}).get("matchingNamespaces", []),
                            "actions": [a.get("action", "") for a in spec.get("actions", [])],
                            "paused": spec.get("paused", False),
                        },
                        tags=["k10", "kasten"],
                    ))
            except Exception as exc:
                logger.warning("k10.fetch_failed", error=str(exc))

            # Restore points (run actions)
            try:
                resp = await client.get(f"{self._endpoint}/v0/runActions", headers=headers)
                for run in resp.json().get("runActions", []):
                    meta = run.get("metadata", {})
                    run_id = meta.get("uid", meta.get("name", ""))
                    entities.append(BaseEntity(
                        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k10:{self._adapter_uuid}:run:{run_id}"),
                        type=EntityType.RESTORE_POINT,
                        external_id=f"run:{run_id}",
                        source_adapter_id=self._adapter_uuid,
                        name=meta.get("name", run_id),
                        status=EntityStatus.ACTIVE if run.get("status", {}).get("state") == "complete" else EntityStatus.UNKNOWN,
                        metadata={
                            "namespace": meta.get("namespace", ""),
                            "policy": run.get("spec", {}).get("actionName", ""),
                            "start_time": run.get("status", {}).get("startTime", ""),
                            "end_time": run.get("status", {}).get("endTime", ""),
                        },
                        tags=["k10", "restore_point"],
                    ))
            except Exception as exc:
                logger.warning("k10.restore_points_failed", error=str(exc))

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            policy_active = self.metrics.entity_gauge("k10_policy_active", "K10 policy active (1=active 0=paused)", ["policy", "adapter"])
            rp_count = self.metrics.entity_gauge("k10_restore_points_total", "K10 restore points count", ["adapter"])
            rp_count.labels(adapter=self.name).set(sum(1 for e in entities if e.type == "restore_point"))
            for e in entities:
                if e.type == "backup_job":
                    active = 0 if e.metadata.get("paused", False) else 1
                    policy_active.labels(policy=e.name, adapter=self.name).set(active)
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        return OperationResult(
            operation_id=op.id, status=OperationStatus.FAILED, error_message="Not implemented"
        )

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError
