"""
Re-exports canonical schemas from zenith_adapter_sdk.
Core-service extends these with additional relational fields.
"""
from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field

# Re-export SDK schemas as the canonical contract
from zenith_adapter_sdk.schemas.base import (  # noqa: F401
    BaseEntity, EntityType, EntityStatus,
    AdapterState, AdapterType,
    ZenithEvent, EventType,
    OperationRequest, OperationResult, OperationType, OperationStatus,
)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# ── VirtualMachine ─────────────────────────────────────────────────────────────

class VMPowerState(str):
    POWERED_ON = "powered_on"
    POWERED_OFF = "powered_off"
    SUSPENDED = "suspended"
    UNKNOWN = "unknown"


class VirtualMachineSpec(BaseModel):
    cpu_count: int
    memory_mb: int
    disk_gb: float
    guest_os: str | None = None
    vm_tools_status: str | None = None


class VirtualMachineSchema(BaseEntity):
    type: EntityType = EntityType.VIRTUAL_MACHINE
    power_state: str = "unknown"
    spec: VirtualMachineSpec | None = None
    ip_addresses: list[str] = Field(default_factory=list)
    host_id: uuid.UUID | None = None
    datastore_ids: list[uuid.UUID] = Field(default_factory=list)
    network_port_ids: list[uuid.UUID] = Field(default_factory=list)
    backup_job_ids: list[uuid.UUID] = Field(default_factory=list)


# ── Host ──────────────────────────────────────────────────────────────────────

class HostSchema(BaseEntity):
    type: EntityType = EntityType.HOST
    cpu_cores: int | None = None
    memory_mb: int | None = None
    in_maintenance: bool = False
    cluster_name: str | None = None
    vm_ids: list[uuid.UUID] = Field(default_factory=list)


# ── Storage ───────────────────────────────────────────────────────────────────

class VolumeSchema(BaseEntity):
    type: EntityType = EntityType.VOLUME
    size_gb: float | None = None
    used_gb: float | None = None
    protocol: str | None = None   # NFS, iSCSI, FC
    storage_array_id: uuid.UUID | None = None


class LUNSchema(BaseEntity):
    type: EntityType = EntityType.LUN
    size_gb: float | None = None
    serial: str | None = None
    storage_array_id: uuid.UUID | None = None


class DatastoreSchema(BaseEntity):
    type: EntityType = EntityType.DATASTORE
    capacity_gb: float | None = None
    free_gb: float | None = None
    datastore_type: str | None = None   # VMFS, NFS, vSAN


# ── Network ───────────────────────────────────────────────────────────────────

class NetworkDeviceSchema(BaseEntity):
    type: EntityType = EntityType.NETWORK_DEVICE
    vendor: str | None = None
    model: str | None = None
    platform: str | None = None   # IOS, NX-OS, EOS, JunOS
    mgmt_ip: str | None = None
    port_count: int | None = None


class PortSchema(BaseEntity):
    type: EntityType = EntityType.PORT
    interface_name: str | None = None
    admin_status: str | None = None
    oper_status: str | None = None
    speed_mbps: int | None = None
    device_id: uuid.UUID | None = None
    vlan_ids: list[int] = Field(default_factory=list)


class VLANSchema(BaseEntity):
    type: EntityType = EntityType.VLAN
    vlan_id: int | None = None
    description: str | None = None
    device_ids: list[uuid.UUID] = Field(default_factory=list)


# ── Kubernetes ────────────────────────────────────────────────────────────────

class KubernetesClusterSchema(BaseEntity):
    type: EntityType = EntityType.KUBERNETES_CLUSTER
    api_server: str | None = None
    k8s_version: str | None = None
    node_count: int | None = None


class KubernetesNodeSchema(BaseEntity):
    type: EntityType = EntityType.KUBERNETES_NODE
    cluster_id: uuid.UUID | None = None
    node_role: str | None = None   # control-plane, worker
    cpu_capacity: int | None = None
    memory_mb: int | None = None
    unschedulable: bool = False


# ── Backup ────────────────────────────────────────────────────────────────────

class BackupJobSchema(BaseEntity):
    type: EntityType = EntityType.BACKUP_JOB
    job_type: str | None = None   # full, incremental, forever-incremental
    schedule: str | None = None   # cron expression
    last_run_status: str | None = None
    last_run_at: str | None = None
    protected_entity_ids: list[uuid.UUID] = Field(default_factory=list)


class RestorePointSchema(BaseEntity):
    type: EntityType = EntityType.RESTORE_POINT
    job_id: uuid.UUID | None = None
    point_in_time: str | None = None
    size_gb: float | None = None
    expiry_at: str | None = None


# ── Physical ──────────────────────────────────────────────────────────────────

class PhysicalServerSchema(BaseEntity):
    type: EntityType = EntityType.PHYSICAL_SERVER
    vendor: str | None = None
    model: str | None = None
    ipmi_ip: str | None = None
    power_state: str | None = None
    bios_version: str | None = None


# ── Adapter registration ───────────────────────────────────────────────────────

class AdapterSchema(BaseModel):
    id: uuid.UUID = Field(default_factory=_uuid)
    name: str
    type: AdapterType
    state: AdapterState = AdapterState.DISCONNECTED
    container_name: str
    endpoint: str
    metrics_endpoint: str
    health_score: float = 0.0
    error_count: int = 0
    last_error: str | None = None
    last_reconcile_at: str | None = None
    reconcile_interval_seconds: int = 300
    circuit_breaker_state: str = "closed"
    config_secret_ref: str | None = None

    model_config = {"use_enum_values": True}


# ── RBAC ──────────────────────────────────────────────────────────────────────

class ResourceType(str):
    VIRTUAL_MACHINE = "virtual_machine"
    HOST = "host"
    STORAGE = "storage"
    NETWORK = "network"
    KUBERNETES = "kubernetes"
    BACKUP = "backup"
    WORKFLOW = "workflow"
    SSH_SESSION = "ssh_session"
    SECRET = "secret"
    ADAPTER = "adapter"
    SYSTEM = "system"


class Action(str):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    SSH_CONNECT = "ssh_connect"
    BACKUP_RESTORE = "backup_restore"
    ADMIN = "admin"


class ScopeType(str):
    GLOBAL = "global"
    ADAPTER = "adapter"
    CLUSTER = "cluster"
    RESOURCE = "resource"


class RBACPolicy(BaseModel):
    id: uuid.UUID = Field(default_factory=_uuid)
    principal_id: uuid.UUID
    principal_type: str        # user | group | service_account
    resource_type: str
    actions: list[str]
    scope_type: str
    scope_id: uuid.UUID | None = None
    conditions: dict[str, Any] = Field(default_factory=dict)
    expires_at: str | None = None


# ── Graph ─────────────────────────────────────────────────────────────────────

class GraphNode(BaseModel):
    node_id: uuid.UUID
    node_type: str
    name: str
    status: str
    adapter_id: uuid.UUID
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: uuid.UUID = Field(default_factory=_uuid)
    source_id: uuid.UUID
    target_id: uuid.UUID
    edge_type: str   # runs_on | uses | connected_to | protected_by | member_of | replicates_to
    weight: float = 1.0
    properties: dict[str, Any] = Field(default_factory=dict)


class BlastRadiusResult(BaseModel):
    root_node_id: uuid.UUID
    affected_nodes: list[GraphNode]
    affected_edges: list[GraphEdge]
    impact_score: float
    critical_path: list[uuid.UUID]
    recommendations: list[str]
