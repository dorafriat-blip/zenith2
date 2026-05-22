"""
Multi-vendor network adapter.
Supports: Cisco IOS/NX-OS, Juniper, Arista EOS, Aruba via NAPALM.
Polling-based with topology discovery via LLDP/CDP.
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any

import structlog

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EventType,
    report_active, report_degraded,
)

from .drivers import DeviceConfig, NAPALMDriver
from .normalizer import normalize_device, normalize_interfaces, normalize_vlans

logger = structlog.get_logger()


class NetworkReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: NetworkAdapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                event_type = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                if cached is None or cached.status != entity.status:
                    await adapter.event_publisher.publish_entity_event(event_type, entity)
                adapter._entity_cache[entity.external_id] = entity

            adapter.metrics.inventory_total.labels(entity_type="network_device").set(
                sum(1 for e in entities if e.type == "network_device")
            )
            adapter._update_entity_metrics(entities)
            logger.info("network.reconcile_done", entity_count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            logger.exception("network.reconcile_failed")
            adapter.metrics.api_error_total.labels(error_type="reconcile").inc()
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class NetworkAdapter(BaseAdapter):
    def __init__(
        self, adapter_id: str, devices: list[dict],
        nats_url: str, nats_password: str | None = None,
    ) -> None:
        super().__init__(
            adapter_id=adapter_id,
            name=f"network-{adapter_id[:8]}",
            adapter_type=AdapterType.NETWORK,
            nats_url=nats_url,
            nats_password=nats_password,
            reconcile_interval=600,
        )
        self._devices = devices  # list of {host, username, password, device_type}
        self._adapter_uuid = uuid.UUID(adapter_id)
        self._drivers: dict[str, NAPALMDriver] = {}

    def _create_reconciler(self, interval: int) -> NetworkReconciler:
        return NetworkReconciler(self, interval)

    async def connect(self) -> None:
        loop = asyncio.get_event_loop()
        connected = 0
        for dev in self._devices:
            config = DeviceConfig(
                hostname=dev.get("hostname", dev["host"]),
                host=dev["host"],
                username=dev["username"],
                password=dev["password"],
                device_type=dev.get("device_type", "cisco_ios"),
                port=dev.get("port", 22),
            )
            driver = NAPALMDriver(config)
            try:
                await self.circuit_breaker.call(loop.run_in_executor, None, driver.connect)
                self._drivers[dev["host"]] = driver
                connected += 1
            except Exception as exc:
                logger.warning("network.device_connect_failed", host=dev["host"], error=str(exc))

        if not connected:
            raise RuntimeError(f"No devices connected out of {len(self._devices)}")
        await report_active(str(self._adapter_uuid))
        logger.info("network.connected", devices=connected)

    async def collect_inventory(self) -> list[BaseEntity]:
        loop = asyncio.get_event_loop()
        entities: list[BaseEntity] = []

        for host, driver in self._drivers.items():
            try:
                facts = await loop.run_in_executor(None, driver.get_facts)
                ifaces = await loop.run_in_executor(None, driver.get_interfaces)
                vlans = await loop.run_in_executor(None, driver.get_vlans)

                device_entity = normalize_device(facts, host, driver.config.device_type, self._adapter_uuid)
                entities.append(device_entity)

                port_entities = normalize_interfaces(ifaces, facts.get("hostname", host), device_entity.id, self._adapter_uuid, mgmt_ip=host)
                entities.extend(port_entities)

                vlan_entities = normalize_vlans(vlans, facts.get("hostname", host), device_entity.id, self._adapter_uuid)
                entities.extend(vlan_entities)

            except Exception as exc:
                logger.warning("network.device_inventory_failed", host=host, error=str(exc))
                self.metrics.api_error_total.labels(error_type="inventory").inc()

        return entities

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        params = op.parameters
        host = params.get("host")
        driver = self._drivers.get(host)
        if not driver:
            return OperationResult(
                operation_id=op.id,
                status=OperationStatus.FAILED,
                error_message=f"Device {host} not connected",
            )

        loop = asyncio.get_event_loop()
        try:
            await self.circuit_breaker.call(self._dispatch_op, op, driver, loop)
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

    async def _dispatch_op(self, op: OperationRequest, driver: NAPALMDriver, loop) -> None:
        params = op.parameters
        if op.type == "network.config_push":
            config_lines = params.get("config_lines", [])
            await loop.run_in_executor(None, driver.send_config, config_lines)
        elif op.type == "network.port_enable":
            iface = params.get("interface")
            await loop.run_in_executor(None, driver.send_config, [f"interface {iface}", "no shutdown"])
        elif op.type == "network.port_disable":
            iface = params.get("interface")
            await loop.run_in_executor(None, driver.send_config, [f"interface {iface}", "shutdown"])
        elif op.type == "network.vlan_assign":
            iface = params.get("interface")
            vlan = params.get("vlan_id")
            await loop.run_in_executor(None, driver.send_config, [
                f"interface {iface}", f"switchport access vlan {vlan}"
            ])
        else:
            raise ValueError(f"Unsupported operation: {op.type}")

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            iface_up = self.metrics.entity_gauge("network_interface_up", "Interface operational state (1=up)", ["device", "interface", "adapter"])
            iface_speed = self.metrics.entity_gauge("network_interface_speed_mbps", "Interface speed Mbps", ["device", "interface", "adapter"])
            device_up = self.metrics.entity_gauge("network_device_up", "Network device reachable (1=up)", ["device", "adapter"])

            for e in entities:
                m = e.metadata
                n = e.name
                lbl = {"adapter": self.name}
                if e.type == "network_device":
                    device_up.labels(device=n, **lbl).set(1 if e.status == "active" else 0)
                elif e.type == "port":
                    # name is "device/interface"
                    parts = n.split("/", 1)
                    dev, iface = (parts[0], parts[1]) if len(parts) == 2 else (n, n)
                    iface_up.labels(device=dev, interface=iface, **lbl).set(1 if m.get("oper_status") == "up" else 0)
                    iface_speed.labels(device=dev, interface=iface, **lbl).set(m.get("speed_mbps", 0))
        except Exception:
            pass

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        loop = asyncio.get_event_loop()
        for driver in self._drivers.values():
            try:
                await loop.run_in_executor(None, driver.disconnect)
            except Exception:
                pass
        await super().shutdown()
