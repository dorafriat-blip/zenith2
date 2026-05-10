from __future__ import annotations

import json
import logging
from typing import Any

import nats
from nats.js import JetStreamContext

from .schemas.base import ZenithEvent, EventType, BaseEntity, EntityType

logger = logging.getLogger(__name__)

SUBJECT_MAP: dict[EventType, str] = {
    EventType.ENTITY_CREATED: "ZENITH.entities.{entity_type}.created",
    EventType.ENTITY_UPDATED: "ZENITH.entities.{entity_type}.updated",
    EventType.ENTITY_DELETED: "ZENITH.entities.{entity_type}.deleted",
    EventType.ADAPTER_STATE_CHANGED: "ZENITH.events.adapter.state_changed",
    EventType.OPERATION_COMPLETED: "ZENITH.operations.completed",
    EventType.OPERATION_FAILED: "ZENITH.operations.failed",
    EventType.ALERT_FIRED: "ZENITH.events.alert.fired",
}


class EventPublisher:
    def __init__(self, nats_url: str, nats_password: str | None = None) -> None:
        self._nats_url = nats_url
        self._nats_password = nats_password
        self._nc: nats.NATS | None = None
        self._js: JetStreamContext | None = None

    async def connect(self) -> None:
        opts: dict[str, Any] = {"servers": self._nats_url}
        if self._nats_password:
            opts["user"] = "zenith"
            opts["password"] = self._nats_password
        self._nc = await nats.connect(**opts)
        self._js = self._nc.jetstream()
        logger.info("EventPublisher connected to NATS")

    async def disconnect(self) -> None:
        if self._nc:
            await self._nc.drain()

    async def publish_entity_event(
        self,
        event_type: EventType,
        entity: BaseEntity,
    ) -> None:
        event = ZenithEvent(
            event_type=event_type,
            source_adapter_id=entity.source_adapter_id,
            entity_id=entity.id,
            entity_type=EntityType(entity.type),
            payload=entity.model_dump(mode="json"),
        )
        subject_template = SUBJECT_MAP.get(event_type, "ZENITH.events.unknown")
        subject = subject_template.format(entity_type=entity.type)
        await self._publish(subject, event)

    async def publish_event(self, event: ZenithEvent, subject: str | None = None) -> None:
        if subject is None:
            subject = SUBJECT_MAP.get(EventType(event.event_type), "ZENITH.events.misc")
        await self._publish(subject, event)

    async def _publish(self, subject: str, event: ZenithEvent) -> None:
        if not self._js:
            raise RuntimeError("EventPublisher not connected")
        payload = event.model_dump_json().encode()
        await self._js.publish(subject, payload)
        logger.debug("Published %s to %s", event.event_type, subject)
