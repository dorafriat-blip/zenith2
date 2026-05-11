"""Convert pyVmomi objects to canonical Zenith entities."""
from __future__ import annotations

import uuid
from typing import Any

from pyVmomi import vim

from zenith_adapter_sdk.schemas.base import BaseEntity, EntityType, EntityStatus


def _status(power_state: str | None) -> EntityStatus:
    mapping = {
        "poweredOn": EntityStatus.ACTIVE,
        "poweredOff": EntityStatus.INACTIVE,
        "suspended": EntityStatus.MAINTENANCE,
    }
    return mapping.get(power_state or "", EntityStatus.UNKNOWN)


def normalize_vm(vm: vim.VirtualMachine, adapter_id: uuid.UUID) -> BaseEntity:
    summary = vm.summary
    config = summary.config
    runtime = summary.runtime
    guest = summary.guest

    ips = []
    if guest and guest.ipAddress:
        ips = [guest.ipAddress]

    entity = BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"vmware:{adapter_id}:{vm._moId}"),
        type=EntityType.VIRTUAL_MACHINE,
        external_id=vm._moId,
        source_adapter_id=adapter_id,
        name=config.name if config else vm._moId,
        status=_status(runtime.powerState if runtime else None),
        metadata={
            "power_state": runtime.powerState if runtime else "unknown",
            "cpu_count": config.numCpu if config else 0,
            "memory_mb": config.memorySizeMB if config else 0,
            "guest_os": config.guestFullName if config else "",
            "vm_tools_status": guest.toolsStatus if guest else "",
            "ip_addresses": ips,
            "datacenter": _get_datacenter(vm),
            "cluster": _get_cluster(vm),
            "host": _get_host(vm),
            "datastore": _get_primary_datastore(vm),
            "disk_gb": _get_disk_gb(config),
            "uuid": config.uuid if config else "",
        },
        tags=["vmware"],
    )
    return entity


def normalize_template(vm: vim.VirtualMachine, adapter_id: uuid.UUID) -> BaseEntity:
    summary = vm.summary
    cfg = summary.config if summary else None  # vim.vm.Summary.ConfigSummary

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"vmware:tpl:{adapter_id}:{vm._moId}"),
        type=EntityType.VM_TEMPLATE,
        external_id=vm._moId,
        source_adapter_id=adapter_id,
        name=cfg.name if cfg else vm._moId,
        status=EntityStatus.ACTIVE,
        metadata={
            "guest_os": cfg.guestFullName if cfg else "",
            "cpu_count": cfg.numCpu if cfg else 0,
            "memory_mb": cfg.memorySizeMB if cfg else 0,
            "datacenter": _get_datacenter(vm),
            "cluster": _get_cluster(vm),
            "datastore": _get_primary_datastore(vm),
            "is_template": True,
        },
        tags=["vmware", "template"],
    )


def normalize_host(host: vim.HostSystem, adapter_id: uuid.UUID) -> BaseEntity:
    summary = host.summary
    hw = summary.hardware if summary else None
    runtime = summary.runtime if summary else None

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"vmware:{adapter_id}:{host._moId}"),
        type=EntityType.HOST,
        external_id=host._moId,
        source_adapter_id=adapter_id,
        name=summary.config.name if summary and summary.config else host._moId,
        status=EntityStatus.ACTIVE if (runtime and runtime.connectionState == "connected") else EntityStatus.ERROR,
        metadata={
            "cpu_cores": hw.numCpuCores if hw else 0,
            "cpu_model": hw.cpuModel if hw else "",
            "memory_mb": (hw.memorySize // (1024 * 1024)) if hw else 0,
            "vendor": hw.vendor if hw else "",
            "model": hw.model if hw else "",
            "in_maintenance": runtime.inMaintenanceMode if runtime else False,
            "connection_state": runtime.connectionState if runtime else "unknown",
            "cluster": _get_cluster(host),
            "datacenter": _get_datacenter(host),
            "num_vms": len(host.vm) if hasattr(host, "vm") and host.vm else 0,
        },
        tags=["vmware"],
    )


def normalize_datastore(ds: vim.Datastore, adapter_id: uuid.UUID) -> BaseEntity:
    summary = ds.summary

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"vmware:{adapter_id}:{ds._moId}"),
        type=EntityType.DATASTORE,
        external_id=ds._moId,
        source_adapter_id=adapter_id,
        name=summary.name if summary else ds._moId,
        status=EntityStatus.ACTIVE if (summary and summary.accessible) else EntityStatus.ERROR,
        metadata={
            "capacity_gb": round(summary.capacity / (1024**3), 2) if summary else 0,
            "free_gb": round(summary.freeSpace / (1024**3), 2) if summary else 0,
            "datastore_type": summary.type if summary else "",
        },
        tags=["vmware"],
    )


def _get_datacenter(obj) -> str:
    parent = getattr(obj, "parent", None)
    while parent:
        if hasattr(parent, "name") and "Datacenter" in type(parent).__name__:
            return parent.name
        parent = getattr(parent, "parent", None)
    return ""


def _get_cluster(obj) -> str:
    parent = getattr(obj, "parent", None)
    while parent:
        t = type(parent).__name__
        if "ClusterComputeResource" in t or "ComputeResource" in t:
            return getattr(parent, "name", "")
        parent = getattr(parent, "parent", None)
    return ""


def _get_host(vm) -> str:
    try:
        runtime = vm.summary.runtime
        if runtime and runtime.host:
            cfg = getattr(runtime.host, "summary", None)
            if cfg and hasattr(cfg, "config") and cfg.config:
                return cfg.config.name
    except Exception:
        pass
    return ""


def _get_primary_datastore(vm) -> str:
    try:
        if vm.datastore:
            return vm.datastore[0].summary.name
    except Exception:
        pass
    return ""


def _get_disk_gb(config) -> float:
    if not config:
        return 0.0
    try:
        total = 0
        for device in config.hardware.device:
            if hasattr(device, "capacityInKB"):
                total += device.capacityInKB
        return round(total / (1024 * 1024), 2)
    except Exception:
        return 0.0
