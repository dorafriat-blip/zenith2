"""
NetApp ONTAP adapter.
Polling-based with reconciliation (ONTAP doesn't have a native watch API like K8s).
Optional EMS event ingestion via separate listener.
"""
from __future__ import annotations

import os
import uuid
from typing import Any

import httpx
import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EventType,
)

from .ontap_client import ONTAPClient
from .normalizer import normalize_volume, normalize_lun, normalize_aggregate, normalize_snapmirror

logger = structlog.get_logger()

CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")


async def _report_state(adapter_id: str, state: str, health_score: float = 0.0, last_error: str | None = None) -> None:
    payload: dict = {"state": state, "health_score": health_score}
    if last_error:
        payload["last_error"] = last_error
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=5.0) as client:
            await client.patch(f"/api/v1/adapters/{adapter_id}/state", json=payload)
    except Exception as exc:
        logger.warning("netapp.state_report_failed", error=str(exc))


class NetAppReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: NetAppAdapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                event_type = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                if cached is None or cached.status != entity.status or cached.metadata != entity.metadata:
                    await adapter.event_publisher.publish_entity_event(event_type, entity)
                adapter._entity_cache[entity.external_id] = entity

            adapter.metrics.inventory_total.labels(entity_type="volume").set(
                sum(1 for e in entities if e.type == "volume")
            )
            adapter.metrics.inventory_total.labels(entity_type="lun").set(
                sum(1 for e in entities if e.type == "lun")
            )
            adapter._update_entity_metrics(entities)
            logger.info("netapp.reconcile_done", entity_count=len(entities))
            await _report_state(str(adapter._adapter_uuid), "active", health_score=1.0)
        except Exception as exc:
            logger.exception("netapp.reconcile_failed")
            adapter.metrics.api_error_total.labels(error_type="reconcile").inc()
            await _report_state(str(adapter._adapter_uuid), "degraded", last_error=str(exc))


def _mock_entities(adapter_uuid: uuid.UUID) -> list[BaseEntity]:
    from zenith_adapter_sdk import EntityType, EntityStatus
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    rows = [
        ("vol_svm_root",  "volume", "online",  {"size_gb": 1,    "used_gb": 0.1,  "svm": "svm0",       "snapshot_count": 0,  "snapshot_policy": "none"}),
        ("vol_data_01",   "volume", "online",  {"size_gb": 500,  "used_gb": 212,  "svm": "svm_prod",   "snapshot_count": 24, "snapshot_policy": "default"}),
        ("vol_data_02",   "volume", "online",  {"size_gb": 1000, "used_gb": 430,  "svm": "svm_prod",   "snapshot_count": 12, "snapshot_policy": "default"}),
        ("vol_logs_01",   "volume", "online",  {"size_gb": 200,  "used_gb": 87,   "svm": "svm_prod",   "snapshot_count": 8,  "snapshot_policy": "hourly"}),
        ("vol_backup_01", "volume", "offline", {"size_gb": 2000, "used_gb": 1100, "svm": "svm_backup", "snapshot_count": 0,  "snapshot_policy": "none"}),
        ("lun_db_01",     "lun",    "online",  {"size_gb": 100,  "volume": "vol_data_01"}),
        ("lun_db_02",     "lun",    "online",  {"size_gb": 200,  "volume": "vol_data_02"}),
        ("aggr0_node1",   "storage_array", "online", {"total_gb": 8000, "used_gb": 3200, "node": "node1"}),
        ("aggr0_node2",   "storage_array", "online", {"total_gb": 8000, "used_gb": 2900, "node": "node2"}),
    ]
    entities = []
    for eid, etype, status, meta in rows:
        entity_type = (
            EntityType.VOLUME if etype == "volume"
            else EntityType.LUN if etype == "lun"
            else EntityType.STORAGE_ARRAY
        )
        entity_status = EntityStatus.ACTIVE if status == "online" else EntityStatus.INACTIVE
        entities.append(BaseEntity(
            id=uuid.uuid5(adapter_uuid, eid),
            type=entity_type,
            external_id=eid,
            source_adapter_id=adapter_uuid,
            name=eid,
            status=entity_status,
            metadata=meta,
            tags=["mock"],
            created_at=now,
            updated_at=now,
            last_seen_at=now,
        ))

    # Mock SnapMirror relationship: vol_data_01 → vol_backup_01
    entities.append(BaseEntity(
        id=uuid.uuid5(adapter_uuid, "snapmirror:vol_data_01->vol_backup_01"),
        type=EntityType.REPLICATION_JOB,
        external_id="mock-sm-1",
        source_adapter_id=adapter_uuid,
        name="vol_data_01 → vol_backup_01",
        status=EntityStatus.ACTIVE,
        metadata={
            "source_volume": "vol_data_01",
            "destination_volume": "vol_backup_01",
            "source_svm": "svm_prod",
            "destination_svm": "svm_backup",
            "state": "snapmirrored",
            "lag_minutes": 15,
            "policy": "MirrorAllSnapshots",
            "healthy": True,
        },
        tags=["mock", "snapmirror"],
        created_at=now,
        updated_at=now,
        last_seen_at=now,
    ))
    return entities


class NetAppAdapter(BaseAdapter):
    def __init__(
        self, adapter_id: str, host: str, username: str, password: str,
        nats_url: str, nats_password: str | None = None, mock_mode: bool = False,
    ) -> None:
        super().__init__(
            adapter_id=adapter_id,
            name=f"netapp-{host}",
            adapter_type=AdapterType.NETAPP,
            nats_url=nats_url,
            nats_password=nats_password,
            reconcile_interval=300,
        )
        self._mock = mock_mode
        self._ontap = ONTAPClient(host, username, password)
        self._adapter_uuid = uuid.UUID(adapter_id)

    def _create_reconciler(self, interval: int) -> NetAppReconciler:
        return NetAppReconciler(self, interval)

    async def connect(self) -> None:
        if self._mock:
            logger.info("netapp.mock_mode_active")
            await _report_state(str(self._adapter_uuid), "active", health_score=1.0)
            return
        await self.circuit_breaker.call(self._ontap.connect)
        logger.info("netapp.connected")
        await _report_state(str(self._adapter_uuid), "active", health_score=1.0)

    async def collect_inventory(self) -> list[BaseEntity]:
        if self._mock:
            return _mock_entities(self._adapter_uuid)

        entities: list[BaseEntity] = []

        volumes = await self.circuit_breaker.call(self._ontap.get_volumes)
        for vol in volumes:
            try:
                entities.append(normalize_volume(vol, self._adapter_uuid))
            except Exception:
                pass

        luns = await self.circuit_breaker.call(self._ontap.get_luns)
        for lun in luns:
            try:
                entities.append(normalize_lun(lun, self._adapter_uuid))
            except Exception:
                pass

        aggregates = await self.circuit_breaker.call(self._ontap.get_aggregates)
        for agg in aggregates:
            try:
                entities.append(normalize_aggregate(agg, self._adapter_uuid))
            except Exception:
                pass

        # SnapMirror replication relationships
        try:
            relationships = await self.circuit_breaker.call(self._ontap.get_snapmirror_relationships)
            for rel in relationships:
                try:
                    entities.append(normalize_snapmirror(rel, self._adapter_uuid))
                except Exception:
                    pass
        except Exception:
            pass

        return entities

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        try:
            await self.circuit_breaker.call(self._dispatch_op, op)
            duration = int((time.monotonic() - start) * 1000)
            self.metrics.operation_total.labels(operation_type=op.type, status="success").inc()
            return OperationResult(
                operation_id=op.id,
                status=OperationStatus.COMPLETED,
                result={"message": "Operation completed"},
                duration_ms=duration,
            )
        except Exception as exc:
            self.metrics.operation_total.labels(operation_type=op.type, status="failed").inc()
            return OperationResult(
                operation_id=op.id,
                status=OperationStatus.FAILED,
                error_message=str(exc),
            )

    async def _dispatch_op(self, op: OperationRequest) -> None:
        params = op.parameters
        vol_uuid = params.get("volume_uuid", str(op.target_entity_id))

        if op.type == "storage.expand":
            new_size_gb = params.get("size_gb", 0)
            await self._ontap.expand_volume(vol_uuid, int(new_size_gb * 1024 ** 3))
        elif op.type == "storage.snapshot":
            snap_name = params.get("name", "zenith-snap")
            await self._ontap.create_snapshot(vol_uuid, snap_name)
        elif op.type == "storage.restore":
            snapshot_uuid = params.get("snapshot_uuid")
            if not snapshot_uuid:
                raise ValueError("snapshot_uuid required for restore")
            await self._ontap.restore_snapshot(vol_uuid, snapshot_uuid)
        elif op.type == "storage.attach":
            lun_uuid = params.get("source_id") or params.get("lun_uuid") or str(op.target_entity_id)
            igroup = params.get("igroup_name")
            svm = params.get("svm_name")
            if not igroup or not svm:
                raise ValueError("igroup_name and svm_name required for attach")
            await self._ontap.map_lun(lun_uuid, igroup, svm)
        elif op.type == "storage.detach":
            lun_uuid = params.get("source_id") or params.get("lun_uuid") or str(op.target_entity_id)
            igroup = params.get("igroup_name")
            svm = params.get("svm_name")
            if not igroup or not svm:
                raise ValueError("igroup_name and svm_name required for detach")
            await self._ontap.unmap_lun(lun_uuid, igroup, svm)
        elif op.type == "storage.break_mirror":
            rel_uuid = params.get("source_id") or params.get("relationship_uuid") or str(op.target_entity_id)
            await self._ontap.break_snapmirror(rel_uuid)
        elif op.type == "storage.resync_mirror":
            rel_uuid = params.get("source_id") or params.get("relationship_uuid") or str(op.target_entity_id)
            await self._ontap.resync_snapmirror(rel_uuid)
        else:
            raise ValueError(f"Unsupported operation: {op.type}")

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            vol_size = self.metrics.entity_gauge("volume_size_gb", "Volume size GB", ["volume", "svm", "adapter"])
            vol_used = self.metrics.entity_gauge("volume_used_gb", "Volume used GB", ["volume", "svm", "adapter"])
            vol_util = self.metrics.entity_gauge("volume_utilization_ratio", "Volume utilization (0-1)", ["volume", "svm", "adapter"])
            agg_cap = self.metrics.entity_gauge("aggregate_capacity_gb", "Aggregate capacity GB", ["aggregate", "adapter"])
            agg_used = self.metrics.entity_gauge("aggregate_used_gb", "Aggregate used GB", ["aggregate", "adapter"])
            lun_size = self.metrics.entity_gauge("lun_size_gb", "LUN size GB", ["lun", "adapter"])

            for e in entities:
                m = e.metadata
                n = e.name
                lbl = {"adapter": self.name}
                if e.type == "volume":
                    size = m.get("size_gb", 0)
                    used = m.get("used_gb", 0)
                    svm = m.get("svm", "")
                    vol_size.labels(volume=n, svm=svm, **lbl).set(size)
                    vol_used.labels(volume=n, svm=svm, **lbl).set(used)
                    vol_util.labels(volume=n, svm=svm, **lbl).set(used / size if size > 0 else 0)
                elif e.type == "storage_array":
                    agg_cap.labels(aggregate=n, **lbl).set(m.get("capacity_gb", 0))
                    agg_used.labels(aggregate=n, **lbl).set(m.get("used_gb", 0))
                elif e.type == "lun":
                    lun_size.labels(lun=n, **lbl).set(m.get("size_gb", 0))
        except Exception:
            pass

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        await self._ontap.disconnect()
        await super().shutdown()
