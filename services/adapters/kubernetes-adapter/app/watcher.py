"""
Kubernetes watch API consumer.
Streams pod/node/deployment events and publishes to NATS.
Falls back to polling if watch stream breaks.
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any, Callable, Coroutine

import structlog
from kubernetes import client, watch

logger = structlog.get_logger()


class K8sWatcher:
    def __init__(self, api_client, adapter_id: uuid.UUID) -> None:
        self._api_client = api_client
        self._adapter_id = adapter_id
        self._tasks: list[asyncio.Task] = []

    def start(self, on_node_event: Callable, on_pod_event: Callable) -> None:
        self._tasks = [
            asyncio.create_task(self._watch_nodes(on_node_event), name="watch-nodes"),
            asyncio.create_task(self._watch_pods(on_pod_event), name="watch-pods"),
        ]

    def stop(self) -> None:
        for t in self._tasks:
            t.cancel()

    async def _watch_nodes(self, callback: Callable) -> None:
        v1 = client.CoreV1Api(self._api_client)
        w = watch.Watch()
        loop = asyncio.get_event_loop()
        while True:
            try:
                def _stream():
                    return w.stream(v1.list_node, timeout_seconds=300)

                for event in await loop.run_in_executor(None, _stream):
                    event_type = event["type"]  # ADDED / MODIFIED / DELETED
                    obj = event["object"]
                    await callback(event_type, obj)
            except asyncio.CancelledError:
                w.stop()
                return
            except Exception as exc:
                logger.warning("k8s_watcher.nodes_error", error=str(exc))
                await asyncio.sleep(15)

    async def _watch_pods(self, callback: Callable) -> None:
        v1 = client.CoreV1Api(self._api_client)
        w = watch.Watch()
        loop = asyncio.get_event_loop()
        while True:
            try:
                def _stream():
                    return w.stream(v1.list_pod_for_all_namespaces, timeout_seconds=300)

                for event in await loop.run_in_executor(None, _stream):
                    await callback(event["type"], event["object"])
            except asyncio.CancelledError:
                w.stop()
                return
            except Exception as exc:
                logger.warning("k8s_watcher.pods_error", error=str(exc))
                await asyncio.sleep(15)
