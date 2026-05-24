from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# ── Entity ────────────────────────────────────────────────────────────────────

class EntityType(str, Enum):
    VIRTUAL_MACHINE = "virtual_machine"
    VM_TEMPLATE = "vm_template"
    HOST = "host"
    KUBERNETES_CLUSTER = "kubernetes_cluster"
    KUBERNETES_NODE = "kubernetes_node"
    KUBERNETES_POD = "kubernetes_pod"
    DATASTORE = "datastore"
    VOLUME = "volume"
    LUN = "lun"
    STORAGE_ARRAY = "storage_array"
    NETWORK_DEVICE = "network_device"
    PORT = "port"
    VLAN = "vlan"
    PHYSICAL_SERVER = "physical_server"
    BACKUP_JOB = "backup_job"
    RESTORE_POINT = "restore_point"
    REPLICATION_JOB = "replication_job"


class EntityStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    UNKNOWN = "unknown"
    ERROR = "error"
    MAINTENANCE = "maintenance"


class BaseEntity(BaseModel):
    id: uuid.UUID = Field(default_factory=_uuid)
    type: EntityType
    external_id: str
    source_adapter_id: uuid.UUID
    name: str
    status: EntityStatus = EntityStatus.UNKNOWN
    desired_state: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)
    last_seen_at: datetime = Field(default_factory=_now)

    model_config = {"use_enum_values": True}


# ── Adapter ───────────────────────────────────────────────────────────────────

class AdapterState(str, Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    ACTIVE = "active"
    DEGRADED = "degraded"
    RECONCILING = "reconciling"
    FAILED = "failed"
    RECOVERING = "recovering"


class AdapterType(str, Enum):
    VMWARE = "vmware"
    KUBERNETES = "kubernetes"
    NETAPP = "netapp"
    NETWORK = "network"
    VEEAM = "veeam"
    K10 = "k10"
    COMMVAULT = "commvault"
    PHYSICAL = "physical"


# ── Events ────────────────────────────────────────────────────────────────────

class EventType(str, Enum):
    ENTITY_CREATED = "entity.created"
    ENTITY_UPDATED = "entity.updated"
    ENTITY_DELETED = "entity.deleted"
    ADAPTER_STATE_CHANGED = "adapter.state_changed"
    OPERATION_REQUESTED = "operation.requested"
    OPERATION_COMPLETED = "operation.completed"
    OPERATION_FAILED = "operation.failed"
    RECONCILE_TRIGGERED = "reconcile.triggered"
    ALERT_FIRED = "alert.fired"
    WORKFLOW_TRIGGERED = "workflow.triggered"


class ZenithEvent(BaseModel):
    event_id: uuid.UUID = Field(default_factory=_uuid)
    event_type: EventType
    source_adapter_id: uuid.UUID | None = None
    entity_id: uuid.UUID | None = None
    entity_type: EntityType | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=_now)
    correlation_id: uuid.UUID | None = None

    model_config = {"use_enum_values": True}


# ── Operations ────────────────────────────────────────────────────────────────

class OperationType(str, Enum):
    VM_POWER_ON = "vm.power_on"
    VM_POWER_OFF = "vm.power_off"
    VM_REBOOT = "vm.reboot"
    VM_SNAPSHOT = "vm.snapshot"
    VM_RESIZE = "vm.resize"
    VM_DEPLOY_FROM_TEMPLATE = "vm.deploy_from_template"
    HOST_MAINTENANCE_MODE = "host.maintenance_mode"
    HOST_EVACUATE = "host.evacuate"
    STORAGE_EXPAND = "storage.expand"
    STORAGE_SNAPSHOT = "storage.snapshot"
    STORAGE_RESTORE = "storage.restore"
    STORAGE_ATTACH = "storage.attach"
    STORAGE_DETACH = "storage.detach"
    K8S_SCALE = "k8s.scale"
    K8S_RESTART_POD = "k8s.restart_pod"
    K8S_DRAIN_NODE = "k8s.drain_node"
    PHYSICAL_POWER_CYCLE = "physical.power_cycle"
    PHYSICAL_POWER_ON = "physical.power_on"
    PHYSICAL_POWER_OFF = "physical.power_off"
    PHYSICAL_HEALTH_CHECK = "physical.health_check"
    NETWORK_VLAN_ASSIGN = "network.vlan_assign"
    NETWORK_PORT_ENABLE = "network.port_enable"
    NETWORK_PORT_DISABLE = "network.port_disable"
    NETWORK_CONFIG_PUSH = "network.config_push"
    STORAGE_BREAK_MIRROR = "storage.break_mirror"
    STORAGE_RESYNC_MIRROR = "storage.resync_mirror"
    BACKUP_START_FAILOVER = "backup.start_failover"


class OperationStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ROLLED_BACK = "rolled_back"


class OperationRequest(BaseModel):
    id: uuid.UUID = Field(default_factory=_uuid)
    type: OperationType
    target_entity_id: uuid.UUID
    target_adapter_id: uuid.UUID
    parameters: dict[str, Any] = Field(default_factory=dict)
    requested_by: uuid.UUID
    reason: str | None = None
    idempotency_key: str = Field(default_factory=lambda: str(_uuid()))

    model_config = {"use_enum_values": True}


class OperationResult(BaseModel):
    operation_id: uuid.UUID
    status: OperationStatus
    result: dict[str, Any] | None = None
    error_message: str | None = None
    duration_ms: int | None = None

    model_config = {"use_enum_values": True}
