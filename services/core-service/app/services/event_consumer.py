"""
NATS JetStream consumer.
Subscribes to ZENITH.entities.> and routes events to entity_service.
Publishes graph update triggers after entity changes.
"""
from __future__ import annotations

import json
import asyncio
import structlog
import nats
from nats.js.api import ConsumerConfig, DeliverPolicy, AckPolicy

from ..config import settings
from ..database import SessionLocal
from . import entity_service
from .graph_trigger import trigger_graph_update, trigger_graph_edge

logger = structlog.get_logger()

_nc = None
_js = None


async def start_consumer() -> None:
    global _nc, _js
    opts: dict = {"servers": settings.nats_url}
    if settings.nats_password:
        opts["user"] = "zenith"
        opts["password"] = settings.nats_password

    try:
        _nc = await nats.connect(**opts)
        _js = _nc.jetstream()
        await _ensure_streams()
        await _js.subscribe(
            "ZENITH.entities.>",
            durable="core-service-entities",
            cb=_handle_entity_event,
            manual_ack=True,
        )
        await _js.subscribe(
            "ZENITH.operations.>",
            durable="core-service-operations",
            cb=_handle_operation_event,
            manual_ack=True,
        )
        logger.info("event_consumer.started")
    except Exception as exc:
        logger.warning("event_consumer.startup_failed", error=str(exc),
                       note="Service continues without NATS — reconnect on next reconcile")


async def stop_consumer() -> None:
    if _nc:
        await _nc.drain()


async def _ensure_streams() -> None:
    try:
        await _js.find_stream("ZENITH-ENTITIES")
    except Exception:
        await _js.add_stream(name="ZENITH-ENTITIES", subjects=["ZENITH.entities.>"])

    try:
        await _js.find_stream("ZENITH-OPERATIONS")
    except Exception:
        await _js.add_stream(name="ZENITH-OPERATIONS", subjects=["ZENITH.operations.>"])

    try:
        await _js.find_stream("ZENITH-EVENTS")
    except Exception:
        await _js.add_stream(name="ZENITH-EVENTS", subjects=["ZENITH.events.>"])

    logger.info("event_consumer.streams_ready")


async def _handle_entity_event(msg) -> None:
    try:
        event = json.loads(msg.data)
        event_type = event.get("event_type", "")
        payload = event.get("payload", {})
        entity_id = event.get("entity_id")

        async with SessionLocal() as db:
            if event_type in ("entity.created", "entity.updated"):
                entity = await entity_service.upsert_entity(db, payload)
                all_tags = list({*(entity.tags or []), *(getattr(entity, "user_tags", None) or [])})
                await trigger_graph_update(
                    entity.id, entity.type, event_type,
                    name=entity.name,
                    status=entity.status,
                    adapter_id=str(entity.source_adapter_id),
                    tags=all_tags,
                )
                # Build graph edges from metadata relationships
                await _build_edges(db, entity)
                logger.info("event_consumer.entity_upserted", entity_id=str(entity.id), type=entity.type)

            elif event_type == "entity.deleted":
                adapter_id = payload.get("source_adapter_id")
                external_id = payload.get("external_id")
                if adapter_id and external_id:
                    import uuid
                    count = await entity_service.delete_entity(db, uuid.UUID(adapter_id), external_id)
                    logger.info("event_consumer.entity_deleted", count=count)

        await msg.ack()
    except Exception:
        logger.exception("event_consumer.entity_event_failed")
        await msg.nak()


async def _build_edges(db, entity) -> None:
    """Infer graph edges from entity metadata. Best-effort, never raises."""
    try:
        meta = entity.metadata_ or {}  # metadata_ is Python attr for "metadata" DB column
        adapter_id = entity.source_adapter_id

        # VM → Host (runs_on)
        if entity.type == "virtual_machine" and meta.get("host"):
            host = await entity_service.find_entity_by_name(db, meta["host"], adapter_id)
            if host:
                await trigger_graph_edge(entity.id, host.id, "runs_on")

        # VM → Datastore (uses)
        if entity.type == "virtual_machine" and meta.get("datastore"):
            ds = await entity_service.find_entity_by_name(db, meta["datastore"], adapter_id)
            if ds:
                await trigger_graph_edge(entity.id, ds.id, "uses")

        # K8s pod → node (runs_on)
        if entity.type == "kubernetes_pod" and meta.get("node_name"):
            node = await entity_service.find_entity_by_name(db, meta["node_name"], adapter_id)
            if node:
                await trigger_graph_edge(entity.id, node.id, "runs_on")

        # K8s node → cluster (member_of)
        if entity.type == "kubernetes_node" and meta.get("cluster_name"):
            cluster = await entity_service.find_entity_by_name(db, meta["cluster_name"], adapter_id)
            if cluster:
                await trigger_graph_edge(entity.id, cluster.id, "member_of")

        # Backup job → protect entities? (protected_by in reverse)
        # Volume → StorageArray (uses)
        if entity.type in ("volume", "lun") and meta.get("svm"):
            svm = await entity_service.find_entity_by_name(db, meta["svm"], adapter_id)
            if svm:
                await trigger_graph_edge(entity.id, svm.id, "uses")

    except Exception as exc:
        logger.debug("event_consumer.edge_build_failed", entity=str(entity.id), error=str(exc))


async def _handle_operation_event(msg) -> None:
    try:
        event = json.loads(msg.data)
        event_type = event.get("event_type", "")
        logger.debug("event_consumer.operation_event", event_type=event_type)
        await msg.ack()
    except Exception:
        logger.exception("event_consumer.operation_event_failed")
        await msg.nak()
