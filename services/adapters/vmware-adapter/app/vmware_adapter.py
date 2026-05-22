"""
VMware vCenter adapter.
Event-driven via vSphere event stream + polling reconciliation fallback.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import threading
import uuid
from typing import Any

import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EventType,
    report_active, report_degraded,
)

from .vcenter_client import VCenterClient
from .normalizer import normalize_vm, normalize_host, normalize_datastore, normalize_template

logger = structlog.get_logger()


class VMwareReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: VMwareAdapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            # Publish updates for changed entities
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                if cached is None or cached.status != entity.status or cached.name != entity.name or cached.type != entity.type:
                    event_type = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                    await adapter.event_publisher.publish_entity_event(event_type, entity)
                    adapter._entity_cache[entity.external_id] = entity

            adapter.metrics.inventory_total.labels(entity_type="virtual_machine").set(
                sum(1 for e in entities if e.type == "virtual_machine")
            )
            adapter.metrics.inventory_total.labels(entity_type="host").set(
                sum(1 for e in entities if e.type == "host")
            )
            adapter._update_entity_metrics(entities)
            logger.info("vmware.reconcile_done", entity_count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            err_str = str(exc)
            logger.error("vmware.reconcile_failed", error=err_str)
            if "NotAuthenticated" in err_str or "session" in err_str.lower():
                logger.info("vmware.session_expired_reconnecting")
                try:
                    await adapter.connect()
                except Exception as conn_exc:
                    logger.error("vmware.reconnect_failed", error=str(conn_exc))
            adapter.metrics.api_error_total.labels(error_type="reconcile").inc()
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class VMwareAdapter(BaseAdapter):
    def __init__(self, adapter_id: str, host: str, port: int, username: str, password: str,
                 nats_url: str, nats_password: str | None = None) -> None:
        super().__init__(
            adapter_id=adapter_id,
            name=f"vmware-{host}",
            adapter_type=AdapterType.VMWARE,
            nats_url=nats_url,
            nats_password=nats_password,
            reconcile_interval=300,
        )
        self._vcenter = VCenterClient(host, port, username, password)  # inventory/reconciler
        self._adapter_uuid = uuid.UUID(adapter_id)
        self._vc_host = host
        self._vc_port = port
        self._vc_user = username
        self._vc_pass = password
        # Single-thread executor: all vCenter op calls run in one dedicated thread, never shared
        self._ops_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="vc-ops")

    def _create_reconciler(self, interval: int) -> VMwareReconciler:
        return VMwareReconciler(self, interval)

    async def connect(self) -> None:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._vcenter.connect)
        logger.info("vmware.connected")
        await report_active(str(self._adapter_uuid))

    async def collect_inventory(self) -> list[BaseEntity]:
        loop = asyncio.get_event_loop()
        entities: list[BaseEntity] = []

        # Fetch templates separately (uses get_all_vms + config.template filter)
        templates = await loop.run_in_executor(None, self._vcenter.get_all_templates)
        template_morefs = {t._moId for t in templates}

        # All VMs — filter out template morefs
        all_vms = await loop.run_in_executor(None, self._vcenter.get_all_vms)
        vms = [v for v in all_vms if v._moId not in template_morefs]

        for vm in vms:
            try:
                entities.append(normalize_vm(vm, self._adapter_uuid))
            except Exception:
                pass

        for tpl in templates:
            try:
                entities.append(normalize_template(tpl, self._adapter_uuid))
            except Exception as exc:
                logger.warning("vmware.template_normalize_failed", error=str(exc), moId=tpl._moId)

        hosts = await loop.run_in_executor(None, self._vcenter.get_all_hosts)
        for host in hosts:
            try:
                entities.append(normalize_host(host, self._adapter_uuid))
            except Exception:
                pass

        datastores = await loop.run_in_executor(None, self._vcenter.get_all_datastores)
        for ds in datastores:
            try:
                entities.append(normalize_datastore(ds, self._adapter_uuid))
            except Exception:
                pass

        return entities

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            vm_power = self.metrics.entity_gauge("vm_power_state", "VM power state (1=on 0=off)", ["vm", "adapter"])
            vm_cpu = self.metrics.entity_gauge("vm_cpu_count", "VM vCPU count", ["vm", "adapter"])
            vm_mem = self.metrics.entity_gauge("vm_memory_mb", "VM memory MB", ["vm", "adapter"])
            host_cpu = self.metrics.entity_gauge("host_cpu_cores", "Host CPU cores", ["host", "adapter"])
            host_mem = self.metrics.entity_gauge("host_memory_mb", "Host memory MB", ["host", "adapter"])
            ds_cap = self.metrics.entity_gauge("datastore_capacity_gb", "Datastore capacity GB", ["datastore", "adapter"])
            ds_free = self.metrics.entity_gauge("datastore_free_gb", "Datastore free GB", ["datastore", "adapter"])

            for e in entities:
                m = e.metadata
                name = e.name
                lbl = {"adapter": self.name}
                if e.type == "virtual_machine":
                    vm_power.labels(vm=name, **lbl).set(1 if e.status == "active" else 0)
                    vm_cpu.labels(vm=name, **lbl).set(m.get("cpu_count", 0))
                    vm_mem.labels(vm=name, **lbl).set(m.get("memory_mb", 0))
                elif e.type == "host":
                    host_cpu.labels(host=name, **lbl).set(m.get("cpu_cores", 0))
                    host_mem.labels(host=name, **lbl).set(m.get("memory_mb", 0))
                elif e.type == "datastore":
                    ds_cap.labels(datastore=name, **lbl).set(m.get("capacity_gb", 0))
                    ds_free.labels(datastore=name, **lbl).set(m.get("free_gb", 0))
        except Exception:
            pass

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        loop = asyncio.get_event_loop()
        moref = op.parameters.get("moref") or str(op.target_entity_id)

        try:
            op_result = await self.circuit_breaker.call(
                self._dispatch_operation, op.type, moref, op.parameters, loop
            )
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

    def _run_op_in_dedicated_thread(self, op_type: str, moref: str, params: dict) -> None:
        """All vCenter ops run in the same dedicated thread — no stub sharing, no races."""
        vc = VCenterClient(self._vc_host, self._vc_port, self._vc_user, self._vc_pass)
        vc.connect()
        try:
            if op_type == "vm.deploy_from_template":
                vc.clone_from_template(
                    params.get("template_moref") or moref,
                    params.get("vm_name", "new-vm"),
                    params.get("datastore_moref") or None,
                    params.get("resource_pool_moref") or None,
                    params.get("folder_moref") or None,
                    params.get("power_on", True),
                )
            elif op_type == "vm.power_on":
                vc.power_on_vm(moref)
            elif op_type == "vm.power_off":
                vc.power_off_vm(moref)
            elif op_type == "vm.reboot":
                vc.reboot_vm(moref)
            elif op_type == "vm.snapshot":
                vc.create_snapshot(moref, params.get("name", "snap"))
            elif op_type == "vm.resize":
                cpu = int(params["num_cpus"]) if params.get("num_cpus") else None
                mem = int(params["memory_mb"]) if params.get("memory_mb") else None
                if cpu is None and mem is None:
                    raise ValueError("vm.resize requires num_cpus or memory_mb")
                vc.resize_vm(moref, num_cpus=cpu, memory_mb=mem)
            elif op_type == "host.maintenance_on":
                vc.enter_maintenance_mode(moref)
            elif op_type == "host.maintenance_off":
                vc.exit_maintenance_mode(moref)
            elif op_type == "host.evacuate":
                vc.evacuate_host(moref)
            else:
                raise ValueError(f"Unsupported operation: {op_type}")
        finally:
            vc.disconnect()

    async def _dispatch_operation(self, op_type: str, moref: str, params: dict, loop) -> None:
        await loop.run_in_executor(
            self._ops_executor,  # dedicated single-thread executor
            self._run_op_in_dedicated_thread, op_type, moref, params
        )

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError
