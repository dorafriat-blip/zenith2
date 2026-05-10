"""
Kubernetes adapter.
Event-driven via K8s watch API + polling reconciliation fallback.
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any

import structlog
from kubernetes import client, config as k8s_config

from zenith_adapter_sdk import (
    BaseAdapter, BaseReconciler, AdapterType,
    OperationRequest, OperationResult, OperationStatus, BaseEntity, EventType,
    report_active, report_degraded,
)

from .normalizer import normalize_cluster, normalize_node, normalize_pod
from .watcher import K8sWatcher

logger = structlog.get_logger()


class K8sReconciler(BaseReconciler):
    async def reconcile(self) -> None:
        adapter: K8sAdapter = self._adapter
        try:
            entities = await adapter.collect_inventory()
            for entity in entities:
                cached = adapter._entity_cache.get(entity.external_id)
                event_type = EventType.ENTITY_CREATED if cached is None else EventType.ENTITY_UPDATED
                if cached is None or cached.status != entity.status:
                    await adapter.event_publisher.publish_entity_event(event_type, entity)
                adapter._entity_cache[entity.external_id] = entity

            adapter.metrics.inventory_total.labels(entity_type="kubernetes_node").set(
                sum(1 for e in entities if e.type == "kubernetes_node")
            )
            adapter.metrics.inventory_total.labels(entity_type="kubernetes_pod").set(
                sum(1 for e in entities if e.type == "kubernetes_pod")
            )
            adapter._update_entity_metrics(entities)
            logger.info("k8s.reconcile_done", entity_count=len(entities))
            await report_active(str(adapter._adapter_uuid))
        except Exception as exc:
            logger.exception("k8s.reconcile_failed")
            adapter.metrics.api_error_total.labels(error_type="reconcile").inc()
            await report_degraded(str(adapter._adapter_uuid), str(exc))


class K8sAdapter(BaseAdapter):
    def __init__(
        self, adapter_id: str, kubeconfig_path: str | None,
        api_server: str | None, token: str | None,
        nats_url: str, nats_password: str | None = None,
    ) -> None:
        super().__init__(
            adapter_id=adapter_id,
            name=f"kubernetes-{adapter_id[:8]}",
            adapter_type=AdapterType.KUBERNETES,
            nats_url=nats_url,
            nats_password=nats_password,
            reconcile_interval=120,
        )
        self._kubeconfig_path = kubeconfig_path
        self._api_server = api_server
        self._token = token
        self._adapter_uuid = uuid.UUID(adapter_id)
        self._api_client: Any = None
        self._v1: Any = None
        self._apps_v1: Any = None
        self._watcher: K8sWatcher | None = None

    def _create_reconciler(self, interval: int) -> K8sReconciler:
        return K8sReconciler(self, interval)

    async def connect(self) -> None:
        loop = asyncio.get_event_loop()

        def _load():
            if self._kubeconfig_path:
                k8s_config.load_kube_config(config_file=self._kubeconfig_path)
            elif self._api_server and self._token:
                configuration = client.Configuration()
                configuration.host = self._api_server
                configuration.api_key = {"authorization": f"Bearer {self._token}"}
                configuration.verify_ssl = False
                return client.ApiClient(configuration)
            else:
                k8s_config.load_incluster_config()
            return client.ApiClient()

        self._api_client = await loop.run_in_executor(None, _load)
        self._v1 = client.CoreV1Api(self._api_client)
        self._apps_v1 = client.AppsV1Api(self._api_client)
        await report_active(str(self._adapter_uuid))

        # Test connectivity
        await loop.run_in_executor(None, self._v1.get_api_resources)

        # Start watch streams
        self._watcher = K8sWatcher(self._api_client, self._adapter_uuid)
        self._watcher.start(self._on_node_event, self._on_pod_event)

        logger.info("k8s.connected")

    async def _on_node_event(self, event_type: str, node_obj: Any) -> None:
        try:
            entity = normalize_node(node_obj, self._adapter_uuid)
            etype = EventType.ENTITY_DELETED if event_type == "DELETED" else (
                EventType.ENTITY_CREATED if entity.external_id not in self._entity_cache
                else EventType.ENTITY_UPDATED
            )
            await self.event_publisher.publish_entity_event(etype, entity)
            if event_type == "DELETED":
                self._entity_cache.pop(entity.external_id, None)
            else:
                self._entity_cache[entity.external_id] = entity
        except Exception:
            logger.exception("k8s.node_event_failed")

    async def _on_pod_event(self, event_type: str, pod_obj: Any) -> None:
        try:
            entity = normalize_pod(pod_obj, self._adapter_uuid)
            etype = EventType.ENTITY_DELETED if event_type == "DELETED" else (
                EventType.ENTITY_CREATED if entity.external_id not in self._entity_cache
                else EventType.ENTITY_UPDATED
            )
            await self.event_publisher.publish_entity_event(etype, entity)
            if event_type == "DELETED":
                self._entity_cache.pop(entity.external_id, None)
            else:
                self._entity_cache[entity.external_id] = entity
        except Exception:
            logger.exception("k8s.pod_event_failed")

    async def collect_inventory(self) -> list[BaseEntity]:
        loop = asyncio.get_event_loop()
        entities: list[BaseEntity] = []

        nodes = await loop.run_in_executor(None, lambda: self._v1.list_node().items)
        for node in nodes:
            try:
                entities.append(normalize_node(node, self._adapter_uuid))
            except Exception:
                pass

        pods = await loop.run_in_executor(None, lambda: self._v1.list_pod_for_all_namespaces().items)
        for pod in pods:
            try:
                entities.append(normalize_pod(pod, self._adapter_uuid))
            except Exception:
                pass

        namespaces = await loop.run_in_executor(None, lambda: self._v1.list_namespace().items)
        version_info = await loop.run_in_executor(None, lambda: client.VersionApi(self._api_client).get_code())
        cluster_entity = normalize_cluster(
            name=f"cluster-{self._adapter_uuid.hex[:8]}",
            api_server=self._api_server or "in-cluster",
            version=f"{version_info.major}.{version_info.minor}",
            node_count=len(nodes),
            namespace_count=len(namespaces),
            pod_count=len(pods),
            adapter_id=self._adapter_uuid,
        )
        entities.append(cluster_entity)
        return entities

    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        import time
        start = time.monotonic()
        loop = asyncio.get_event_loop()

        try:
            await self.circuit_breaker.call(self._dispatch_op, op, loop)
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

    async def _dispatch_op(self, op: OperationRequest, loop) -> None:
        params = op.parameters
        ns = params.get("namespace", "default")
        name = params.get("name", "")

        if op.type == "k8s.scale":
            replicas = params.get("replicas", 1)
            await loop.run_in_executor(None, lambda: self._apps_v1.patch_namespaced_deployment(
                name=name, namespace=ns,
                body={"spec": {"replicas": replicas}},
            ))
        elif op.type == "k8s.restart_pod":
            await loop.run_in_executor(None, lambda: self._v1.delete_namespaced_pod(name, ns))
        elif op.type == "k8s.drain_node":
            body = {"spec": {"unschedulable": True}}
            await loop.run_in_executor(None, lambda: self._v1.patch_node(name, body))
        else:
            raise ValueError(f"Unsupported operation: {op.type}")

    def _update_entity_metrics(self, entities: list) -> None:
        try:
            pod_restarts = self.metrics.entity_gauge("k8s_pod_restarts_total", "Pod container restart count", ["pod", "namespace", "adapter"])
            node_cpu = self.metrics.entity_gauge("k8s_node_cpu_allocatable", "Node allocatable CPU cores", ["node", "adapter"])
            node_mem = self.metrics.entity_gauge("k8s_node_memory_allocatable_mb", "Node allocatable memory MB", ["node", "adapter"])
            node_ready = self.metrics.entity_gauge("k8s_node_ready", "Node ready (1=ready 0=not)", ["node", "adapter"])

            for e in entities:
                m = e.metadata
                n = e.name
                lbl = {"adapter": self.name}
                if e.type == "kubernetes_pod":
                    pod_restarts.labels(pod=n.split("/")[-1], namespace=m.get("namespace", ""), **lbl).set(m.get("restart_count", 0))
                elif e.type == "kubernetes_node":
                    try:
                        cpu_str = str(m.get("cpu_allocatable", m.get("cpu_capacity", "0")))
                        cpu_val = float(cpu_str.replace("m", "")) / (1000 if "m" in cpu_str else 1)
                    except Exception:
                        cpu_val = 0
                    node_cpu.labels(node=n, **lbl).set(cpu_val)
                    node_mem.labels(node=n, **lbl).set(m.get("memory_allocatable_mb", m.get("memory_mb", 0)))
                    node_ready.labels(node=n, **lbl).set(1 if e.status == "active" else 0)
        except Exception:
            pass

    async def normalize(self, raw: Any) -> BaseEntity:
        raise NotImplementedError

    async def shutdown(self) -> None:
        if self._watcher:
            self._watcher.stop()
        await super().shutdown()
