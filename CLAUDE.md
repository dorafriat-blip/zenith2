# 🧠 AIR-GAPPED INFRASTRUCTURE CONTROL APPLIANCE  
## Master Architecture & System Design Specification

---

# 🎯 1. SYSTEM OVERVIEW

Design a **production-grade, air-gapped infrastructure management appliance** delivered as a **Docker-based Linux OVA system** with restricted OS access (ESXi-like appliance model).

The platform provides a unified control plane for:

- Compute infrastructure (VMware, Kubernetes, physical servers)
- Storage systems (NetApp ONTAP + extensible vendors)
- Network devices (multi-vendor topology-aware)
- Backup systems (Veeam, K10, Commvault)
- Automation & orchestration
- SSH-based operations (bastion-style web terminal)
- Observability (metrics, logs, dashboards)
- Cross-domain dependency intelligence

---

# ⚙️ 2. DEPLOYMENT CONSTRAINTS

- Fully air-gapped (no internet dependency)
- Single OVA appliance deployment
- All services containerized (Docker-based runtime)
- No external SaaS dependencies
- Restricted OS shell access (appliance mode)
- Active Directory authentication required
- Deterministic offline upgrade model

---

# 🧱 3. CORE ARCHITECTURE PRINCIPLES

- Event-driven architecture (NOT polling-only)
- Hybrid data model (events + reconciliation polling)
- Strict separation of planes:
  - Data Plane (inventory/state)
  - Control Plane (Day-2 actions)
  - Metrics Plane (observability)
  - Automation Plane (workflows)
- Zero-trust internal service communication
- Adapter isolation as a first-class design primitive
- Everything is eventually reconciled

---

# 🔌 4. ADAPTER FRAMEWORK

Each adapter runs as an isolated Docker container.

## Responsibilities:
- Connect to external system
- Collect inventory + state
- Publish normalized entities
- Execute Day-2 operations
- Maintain local cache for reconciliation

---

## 4.1 HYBRID DATA MODEL

### Event-driven sources:
- vCenter event streams
- Kubernetes watchers
- network syslog (optional future)

### Polling sources:
- Storage systems (ONTAP)
- network devices
- backup systems

---

## 4.2 STATE MACHINE

- DISCONNECTED
- CONNECTING
- ACTIVE
- DEGRADED
- RECONCILING
- FAILED
- RECOVERING

---

# 📦 5. CANONICAL DATA MODEL

Unified entities:

- VirtualMachine
- Host
- KubernetesCluster / Node / Pod
- Datastore / Volume / LUN
- NetworkDevice / Port / VLAN
- PhysicalServer
- BackupJob / RestorePoint

---

Each entity includes:
- id
- type
- external_id
- source adapter
- metadata
- relationships graph
- status
- desired_state
- timestamps

---

# ⚡ 6. DAY-2 OPERATIONS ENGINE

## Compute:
- power on/off
- reboot
- snapshot
- resize

## Host:
- maintenance mode
- workload evacuation

## Storage:
- expand volume
- attach/detach
- snapshot
- restore

## Kubernetes:
- scale deployment
- restart pod
- drain node

## Physical:
- IPMI power cycle
- health check

## Network:
- VLAN assignment
- port enable/disable
- config push via SSH

---

# 📊 7. METRICS PIPELINE (STRICT SEPARATION)

🚫 Metrics MUST NOT pass through message bus

## Models:
- Pull (/metrics endpoint scraper)
- Push (OTLP / remote_write)

## Flow:
Adapter → Collector → TSDB

## Storage:
- Prometheus / VictoriaMetrics / TimescaleDB

---

# 📈 8. MONITORING & DASHBOARDS

- Per-entity dashboards
- Cross-domain correlation
- Time-series visualization
- Health aggregation

Metrics:
- CPU, memory
- latency, IOPS
- packet loss
- cluster health

---

# 💾 9. BACKUP & REPLICATION INTEGRATION

Supports:
- Veeam
- Kasten K10
- Commvault

Tracks:
- Backup jobs
- Restore points
- Protected/unprotected assets

Entities:
- BackupJob
- ProtectedAsset
- RestorePoint

---

# 🔁 10. ORCHESTRATION ENGINE

Users upload scripts:
- PowerShell
- Python

Execution model:
- isolated container per execution
- RBAC enforced
- no direct system access

Workflow model:
- triggers
- steps
- conditions
- retries

---

# 🖥️ 11. WEB SSH TERMINAL (BASTION MODEL)

Browser-based SSH access via controlled proxy.

## Architecture:
Browser → Terminal Service → SSH Proxy → Target

## Security:
- no direct SSH exposure
- ephemeral credentials
- session recording optional
- full RBAC enforcement

## Features:
- multi-session tabs
- multi-host execution
- command broadcasting (controlled)

---

# 🔐 12. RBAC SYSTEM

Entities:
- Users (Active Directory)
- Groups
- Service accounts

Resources:
- Infrastructure objects
- Backup objects
- Workflows
- SSH sessions
- Secrets

Actions:
- read/write
- Day-2 operations
- workflow execution
- ssh_connect
- backup_restore

Scope:
- global
- adapter-level
- cluster-level
- resource-level

---

# 🔐 13. SECRETS VAULT SYSTEM

- AES-256-GCM encryption
- never exposed to containers
- runtime-only injection

Components:
- Vault service
- Key manager
- encrypted store
- secret injector

Access:
- RBAC controlled
- ephemeral tokens
- full audit logging

---

# 🔁 14. ADAPTER FAILURE ISOLATION & SELF-HEALING

Failure types:
- hard
- soft
- data inconsistency
- systemic

Isolation:
- per-container isolation
- per-adapter failure domain

Self-healing:
- restart
- recreate container
- reconcile state
- fallback to polling

Circuit breaker:
- CLOSED
- OPEN
- HALF-OPEN

---

# 🌐 15. NETWORK DEVICE SUPPORT

Supports:
- Cisco IOS / NX-OS
- Juniper JunOS
- Arista EOS
- Aruba / HP
- generic SSH devices

Capabilities:
- SSH-based control
- topology discovery
- VLAN / port management
- config backup/restore
- config drift detection

## Topology engine:
- builds full network graph
- links ports, devices, VLANs

---

# 💽 16. STORAGE INTEGRATION

## Supports:
- NetApp ONTAP (MANDATORY)
- extensible storage vendors

ONTAP capabilities:
- volumes, aggregates, LUNs
- snapshots
- SnapMirror replication
- performance metrics

Model:
- polling-based reconciliation
- optional EMS event ingestion

---

# 📡 17. MESSAGE BUS DESIGN

Used ONLY for:
- state changes
- control actions
- workflow events

NOT used for metrics.

---

# 🌐 18. GLOBAL DEPENDENCY GRAPH ENGINE

A unified cross-domain infrastructure graph.

## Node types:
- VM, Host
- Volume, LUN, StorageArray
- NetworkDevice, Port, VLAN
- BackupJob, RestorePoint
- PhysicalServer

## Edge types:
- runs_on
- uses
- connected_to
- protected_by

---

## Capabilities:
- dependency tracking
- blast radius analysis
- root cause analysis
- impact simulation

---

## Query examples:
- "what breaks if switch fails?"
- "what depends on this VM?"
- "which backups protect this system?"

---

# 🔄 19. DATA FLOW ARCHITECTURE

Adapter → Normalizer → Event Bus / Metrics Pipeline → Storage → Graph Engine

---

# 📦 20. APPLIANCE LIFECYCLE MANAGEMENT

NO registry.

Instead:
- signed offline bundles
- tar-based images
- docker load upgrade process

Upgrade flow:
1. upload bundle
2. verify signature
3. load images
4. apply services
5. run migrations
6. rollback if failure

---

# 🧯 21. OBSERVABILITY

- structured logs
- metrics (TSDB)
- optional tracing

Each adapter emits:
- health score
- error rate
- latency
- event lag

---

# 🔐 22. SECURITY MODEL

- mTLS internal communication
- RBAC everywhere
- secrets vault isolation
- no OS-level access
- full audit trail
- SSH session recording optional

---

# 🧠 FINAL SYSTEM RESULT

This system is:

> A unified, air-gapped infrastructure intelligence + control + automation platform

It combines:
- Infrastructure inventory
- Observability
- Automation
- Backup intelligence
- Network topology awareness
- Dependency graph reasoning

---

# ⚠️ DESIGN CONSTRAINTS

- Fully offline
- Enterprise-grade reliability
- Deterministic behavior
- Scalable to thousands of entities
- No cloud dependency
- Strong isolation between subsystems

---

# 📌 OUTPUT EXPECTATION FOR CLAUDE

Claude must produce:

1. Full architecture diagram (text)
2. Component breakdown
3. Data models (JSON schema)
4. Adapter framework design
5. Metrics pipeline design
6. Backup integration design
7. Orchestration engine design
8. RBAC model
9. Secrets vault design
10. Dependency graph engine design
11. Failure isolation system
12. Example end-to-end workflows