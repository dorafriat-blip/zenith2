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


def _policy_status(spec: dict) -> EntityStatus:
    if spec.get("paused", False):
        return EntityStatus.INACTIVE
    return EntityStatus.ACTIVE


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
            adapter.metrics.inventory_total.labels(entity_type="backup_job").set(
                sum(1 for e in entities if e.type == "backup_job")
            )
            adapter.metrics.inventory_total.labels(entity_type="restore_point").set(
                sum(1 for e in entities if e.type == "restore_point")
            )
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
        self._client: httpx.AsyncClient | None = None

    def _create_reconciler(self, interval: int) -> K10Reconciler:
        return K10Reconciler(self, interval)

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    async def connect(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self._endpoint,
            headers=self._headers(),
            timeout=30.0,
            verify=False,
        )
        resp = await self._client.get("/v0/policies")
        resp.raise_for_status()
        logger.info("k10.connected", endpoint=self._endpoint)
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        entities = []

        # Policies → BACKUP_JOB
        try:
            resp = await self.circuit_breaker.call(self._client.get, "/v0/policies")
            resp.raise_for_status()
            for policy in resp.json().get("policies", []):
                meta = policy.get("metadata", {})
                name = meta.get("name", "")
                namespace = meta.get("namespace", "kasten-io")
                spec = policy.get("spec", {})
                # external_id encodes namespace+name for operation dispatch
                ext_id = f"policy:{namespace}/{name}"
                entities.append(BaseEntity(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k10:{self._adapter_uuid}:{ext_id}"),
                    type=EntityType.BACKUP_JOB,
                    external_id=ext_id,
                    source_adapter_id=self._adapter_uuid,
                    name=name,
                    status=_policy_status(spec),
                    metadata={
                        "namespace": namespace,
                        "frequency": spec.get("frequency", ""),
                        "retention": spec.get("retention", {}),
                        "selector": spec.get("selector", {}).get("matchingNamespaces", []),
                        "actions": [a.get("action", "") for a in spec.get("actions", [])],
                        "paused": spec.get("paused", False),
                    },
                    tags=["k10", "kasten"],
                ))
        except Exception:
            logger.warning("k10.fetch_policies_failed")

        # RunActions → RESTORE_POINT (completed backup runs)
        try:
            resp = await self.circuit_breaker.call(self._client.get, "/v0/runActions")
            resp.raise_for_status()
            for run in resp.json().get("runActions", []):
                meta = run.get("metadata", {})
                run_name = meta.get("name", "")
                namespace = meta.get("namespace", "")
                run_status = run.get("status", {})
                state = run_status.get("state", "")
                ext_id = f"run:{namespace}/{run_name}"
                entities.append(BaseEntity(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k10:{self._adapter_uuid}:{ext_id}"),
                    type=EntityType.RESTORE_POINT,
                    external_id=ext_id,
                    source_adapter_id=self._adapter_uuid,
                    name=run_name,
                    status=EntityStatus.ACTIVE if state == "complete" else (
                        EntityStatus.ERROR if state == "failed" else EntityStatus.UNKNOWN
                    ),
                    metadata={
                        "namespace": namespace,
                        "policy": run.get("spec", {}).get("subject", {}).get("name", ""),
                        "state": state,
                        "start_time": run_status.get("startTime", ""),
                        "end_time": run_status.get("endTime", ""),
                    },
                    tags=["k10", "restore_point"],
                ))
        except Exception:
            logger.warning("k10.fetch_runactions_failed")

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            policy_active = self.metrics.entity_gauge(
                "k10_policy_active", "K10 policy active (1=active 0=paused)", ["policy", "adapter"]
            )
            rp_total = self.metrics.entity_gauge(
                "k10_restore_points_total", "K10 restore points count", ["adapter"]
            )
            rp_total.labels(adapter=self.name).set(sum(1 for e in entities if e.type == "restore_point"))
            for e in entities:
                if e.type == "backup_job":
                    policy_active.labels(policy=e.name, adapter=self.name).set(
                        0 if e.metadata.get("paused") else 1
                    )
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        source_id = op.parameters.get("source_id", "")

        try:
            if op.type == "backup.trigger":
                # source_id format: "policy:{namespace}/{name}"
                policy_part = source_id.removeprefix("policy:")
                if "/" not in policy_part:
                    return OperationResult(
                        operation_id=op.id, status=OperationStatus.FAILED,
                        error_message=f"Cannot parse policy from source_id: {source_id!r}",
                    )
                namespace, name = policy_part.split("/", 1)
                body = {
                    "apiVersion": "actions.kio.kasten.io/v1alpha1",
                    "kind": "RunAction",
                    "metadata": {"namespace": namespace},
                    "spec": {
                        "subject": {
                            "apiVersion": "config.kio.kasten.io/v1alpha1",
                            "kind": "Policy",
                            "name": name,
                            "namespace": namespace,
                        }
                    },
                }
                resp = await self.circuit_breaker.call(self._client.post, "/v0/runActions", json=body)
                resp.raise_for_status()

            else:
                return OperationResult(
                    operation_id=op.id, status=OperationStatus.FAILED,
                    error_message=f"Unsupported operation: {op.type}",
                )

            duration = int((time.monotonic() - start) * 1000)
            self.metrics.operation_total.labels(operation_type=op.type, status="success").inc()
            return OperationResult(
                operation_id=op.id, status=OperationStatus.COMPLETED,
                result={"message": "Operation accepted"}, duration_ms=duration,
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
            await self._client.aclose()
        await super().shutdown()
