"""Physical server adapter — IPMI-based inventory and power control."""
from __future__ import annotations

import asyncio
import concurrent.futures
import uuid
from typing import Any

import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EntityType, EntityStatus, EventType,
    report_active, report_degraded,
)
from .ipmi_client import IPMIClient

logger = structlog.get_logger()

_POWER_STATUS = {"on": EntityStatus.ACTIVE, "off": EntityStatus.INACTIVE}
_HEALTH_STATUS = {"ok": EntityStatus.ACTIVE, "warning": EntityStatus.MAINTENANCE, "critical": EntityStatus.ERROR}


class PhysicalReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: PhysicalAdapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                etype = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                if cached is None or cached.status != entity.status:
                    await adapter.event_publisher.publish_entity_event(etype, entity)
                adapter._entity_cache[entity.external_id] = entity
            adapter.metrics.inventory_total.labels(entity_type="physical_server").set(len(entities))
            adapter._update_entity_metrics(entities)
            logger.info("physical.reconcile_done", count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            logger.exception("physical.reconcile_failed")
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class PhysicalAdapter(BaseAdapter):
    def __init__(
        self,
        adapter_id: str,
        devices: list[dict],
        nats_url: str,
        nats_password: str | None = None,
    ) -> None:
        super().__init__(
            adapter_id=adapter_id,
            name=f"physical-{adapter_id[:8]}",
            adapter_type=AdapterType.PHYSICAL,
            nats_url=nats_url,
            nats_password=nats_password,
            reconcile_interval=120,
        )
        self._devices = devices  # [{name, host, username, password, port?}]
        self._adapter_uuid = uuid.UUID(adapter_id)
        self._clients: dict[str, IPMIClient] = {}
        # All IPMI calls run in one dedicated thread — pyghmi is not async
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="ipmi"
        )

    def _create_reconciler(self, interval: int) -> PhysicalReconciler:
        return PhysicalReconciler(self, interval)

    async def connect(self) -> None:
        loop = asyncio.get_event_loop()
        connected = 0
        for dev in self._devices:
            client = IPMIClient(
                host=dev["host"],
                username=dev["username"],
                password=dev["password"],
                port=int(dev.get("port", 623)),
            )
            try:
                await loop.run_in_executor(self._executor, client.connect)
                self._clients[dev["host"]] = client
                connected += 1
                logger.info("physical.device_connected", host=dev["host"])
            except Exception as exc:
                logger.warning("physical.device_connect_failed", host=dev["host"], error=str(exc))

        if not connected:
            raise RuntimeError(f"No IPMI devices reachable out of {len(self._devices)}")
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        loop = asyncio.get_event_loop()
        entities: list[BaseEntity] = []

        for dev in self._devices:
            host = dev["host"]
            client = self._clients.get(host)
            if not client:
                continue
            try:
                power = await loop.run_in_executor(self._executor, client.get_power_state)
                health = await loop.run_in_executor(self._executor, client.get_health)
                bmc_info = await loop.run_in_executor(self._executor, client.get_bmc_info)

                power_status = _POWER_STATUS.get(power, EntityStatus.UNKNOWN)
                health_status = _HEALTH_STATUS.get(health.get("status", "ok"), EntityStatus.UNKNOWN)

                # Worst of power+health determines entity status
                status = (
                    EntityStatus.ERROR if health_status == EntityStatus.ERROR
                    else EntityStatus.MAINTENANCE if health_status == EntityStatus.MAINTENANCE
                    else power_status
                )

                ext_id = f"physical:{host}"
                entities.append(BaseEntity(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"physical:{self._adapter_uuid}:{host}"),
                    type=EntityType.PHYSICAL_SERVER,
                    external_id=ext_id,
                    source_adapter_id=self._adapter_uuid,
                    name=dev.get("name", host),
                    status=status,
                    metadata={
                        "bmc_host": host,
                        "power_state": power,
                        "health_status": health.get("status", "unknown"),
                        "bad_sensors": health.get("bad_sensors", []),
                        "manufacturer": bmc_info.get("manufacturer", ""),
                        "firmware": bmc_info.get("firmware", ""),
                        "ipmi_version": bmc_info.get("ipmi_version", ""),
                    },
                    tags=["physical", "ipmi"],
                ))
            except Exception as exc:
                logger.warning("physical.device_inventory_failed", host=host, error=str(exc))
                self.metrics.api_error_total.labels(error_type="inventory").inc()

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            server_up = self.metrics.entity_gauge(
                "physical_server_power_on", "Physical server power state (1=on 0=off)", ["server", "adapter"]
            )
            server_health = self.metrics.entity_gauge(
                "physical_server_health_ok", "Physical server health (1=ok 0=degraded)", ["server", "adapter"]
            )
            for e in entities:
                lbl = {"server": e.name, "adapter": self.name}
                server_up.labels(**lbl).set(1 if e.metadata.get("power_state") == "on" else 0)
                server_health.labels(**lbl).set(1 if e.metadata.get("health_status") == "ok" else 0)
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        params = op.parameters
        host = params.get("bmc_host") or params.get("host")

        # Derive host from external_id if not in params
        if not host:
            source_id = params.get("source_id", "")
            host = source_id.removeprefix("physical:")

        client = self._clients.get(host)
        if not client:
            return OperationResult(
                operation_id=op.id, status=OperationStatus.FAILED,
                error_message=f"No IPMI connection for host {host!r}",
            )

        loop = asyncio.get_event_loop()
        try:
            result_data: dict = {}

            if op.type == "physical.power_cycle":
                await loop.run_in_executor(self._executor, client.power_cycle)

            elif op.type == "physical.power_on":
                await loop.run_in_executor(self._executor, client.power_on)

            elif op.type == "physical.power_off":
                await loop.run_in_executor(self._executor, client.power_off)

            elif op.type == "physical.health_check":
                health = await loop.run_in_executor(self._executor, client.get_health)
                sensors = await loop.run_in_executor(self._executor, client.get_sensor_readings)
                result_data = {"health": health, "sensors": sensors[:50]}

            else:
                return OperationResult(
                    operation_id=op.id, status=OperationStatus.FAILED,
                    error_message=f"Unsupported operation: {op.type}",
                )

            duration = int((time.monotonic() - start) * 1000)
            self.metrics.operation_total.labels(operation_type=op.type, status="success").inc()
            return OperationResult(
                operation_id=op.id, status=OperationStatus.COMPLETED,
                result=result_data or {"message": "Operation completed"},
                duration_ms=duration,
            )
        except Exception as exc:
            self.metrics.operation_total.labels(operation_type=op.type, status="failed").inc()
            return OperationResult(
                operation_id=op.id, status=OperationStatus.FAILED, error_message=str(exc)
            )

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        loop = asyncio.get_event_loop()
        for client in self._clients.values():
            try:
                await loop.run_in_executor(self._executor, client.disconnect)
            except Exception:
                pass
        self._executor.shutdown(wait=False)
        await super().shutdown()
