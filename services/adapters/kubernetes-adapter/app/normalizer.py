"""Convert kubernetes Python client objects to canonical Zenith entities."""
from __future__ import annotations

import uuid
from typing import Any

from zenith_adapter_sdk.schemas.base import BaseEntity, EntityType, EntityStatus


def _pod_status(phase: str | None) -> EntityStatus:
    mapping = {
        "Running": EntityStatus.ACTIVE,
        "Succeeded": EntityStatus.INACTIVE,
        "Failed": EntityStatus.ERROR,
        "Pending": EntityStatus.UNKNOWN,
    }
    return mapping.get(phase or "", EntityStatus.UNKNOWN)


def _node_status(conditions: list) -> EntityStatus:
    for cond in (conditions or []):
        if cond.type == "Ready":
            return EntityStatus.ACTIVE if cond.status == "True" else EntityStatus.ERROR
    return EntityStatus.UNKNOWN


def normalize_cluster(
    name: str, api_server: str, version: str, node_count: int, adapter_id: uuid.UUID,
    namespace_count: int = 0, pod_count: int = 0,
) -> BaseEntity:
    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k8s:{adapter_id}:cluster:{name}"),
        type=EntityType.KUBERNETES_CLUSTER,
        external_id=f"cluster:{name}",
        source_adapter_id=adapter_id,
        name=name,
        status=EntityStatus.ACTIVE,
        metadata={
            "api_server": api_server,
            "k8s_version": version,
            "node_count": node_count,
            "namespace_count": namespace_count,
            "pod_count": pod_count,
        },
        tags=["kubernetes"],
    )


def normalize_node(node: Any, adapter_id: uuid.UUID) -> BaseEntity:
    meta = node.metadata
    spec = node.spec
    status = node.status
    conditions = status.conditions if status else []
    capacity = status.capacity if status else {}
    labels = meta.labels or {}

    role = "worker"
    for label in labels:
        if "control-plane" in label or "master" in label:
            role = "control-plane"
            break

    cpu_cap = capacity.get("cpu", "0")
    mem_cap = capacity.get("memory", "0Ki")
    mem_mb = _parse_memory_mb(mem_cap)

    alloc = status.allocatable if status else {}
    node_info = status.node_info if status else None

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k8s:{adapter_id}:node:{meta.name}"),
        type=EntityType.KUBERNETES_NODE,
        external_id=f"node:{meta.name}",
        source_adapter_id=adapter_id,
        name=meta.name,
        status=_node_status(conditions),
        metadata={
            "node_role": role,
            "cpu_capacity": cpu_cap,
            "memory_mb": mem_mb,
            "cpu_allocatable": alloc.get("cpu", cpu_cap),
            "memory_allocatable_mb": _parse_memory_mb(alloc.get("memory", "0Ki")),
            "unschedulable": bool(spec.unschedulable) if spec else False,
            "kubelet_version": node_info.kubelet_version if node_info else "",
            "kernel_version": node_info.kernel_version if node_info else "",
            "os_image": node_info.os_image if node_info else "",
            "container_runtime": node_info.container_runtime_version if node_info else "",
            "architecture": node_info.architecture if node_info else "",
        },
        tags=["kubernetes", f"role:{role}"],
    )


def normalize_pod(pod: Any, adapter_id: uuid.UUID) -> BaseEntity:
    meta = pod.metadata
    spec = pod.spec
    status = pod.status

    owner = ""
    if meta.owner_references:
        ref = meta.owner_references[0]
        owner = f"{ref.kind}/{ref.name}"

    images = []
    if spec and spec.containers:
        images = [c.image for c in spec.containers if c.image]

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"k8s:{adapter_id}:pod:{meta.namespace}:{meta.name}"),
        type=EntityType.KUBERNETES_POD,
        external_id=f"pod:{meta.namespace}/{meta.name}",
        source_adapter_id=adapter_id,
        name=f"{meta.namespace}/{meta.name}",
        status=_pod_status(status.phase if status else None),
        metadata={
            "namespace": meta.namespace,
            "phase": status.phase if status else "Unknown",
            "node_name": spec.node_name if spec else "",
            "pod_ip": status.pod_ip if status else "",
            "containers": [c.name for c in (spec.containers or [])] if spec else [],
            "images": images,
            "restart_count": sum(
                cs.restart_count for cs in (status.container_statuses or [])
            ) if status and status.container_statuses else 0,
            "owner": owner,
            "service_account": spec.service_account_name if spec else "",
            "qos_class": status.qos_class if status else "",
        },
        tags=["kubernetes", f"ns:{meta.namespace}"],
    )


def _parse_memory_mb(mem_str: str) -> int:
    if mem_str.endswith("Ki"):
        return int(mem_str[:-2]) // 1024
    if mem_str.endswith("Mi"):
        return int(mem_str[:-2])
    if mem_str.endswith("Gi"):
        return int(mem_str[:-2]) * 1024
    try:
        return int(mem_str) // (1024 * 1024)
    except ValueError:
        return 0
