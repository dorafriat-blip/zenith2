from __future__ import annotations

import asyncio
import logging
import os
from abc import ABC, abstractmethod
from typing import Any

from fastapi import FastAPI, Response
from fastapi.responses import PlainTextResponse

from .circuit_breaker import CircuitBreaker
from .event_publisher import EventPublisher
from .metrics_exporter import AdapterMetrics
from .reconciler import BaseReconciler
from .schemas.base import (
    AdapterState, AdapterType, BaseEntity,
    OperationRequest, OperationResult, OperationStatus,
)
from .state_machine import AdapterStateMachine

logger = logging.getLogger(__name__)


class BaseAdapter(ABC):
    """
    Every adapter inherits from this class.
    Provides: state machine, circuit breaker, event publisher, metrics, reconciler.
    """

    def __init__(
        self,
        adapter_id: str,
        name: str,
        adapter_type: AdapterType,
        nats_url: str,
        nats_password: str | None = None,
        reconcile_interval: int = 300,
    ) -> None:
        self.id = adapter_id
        self.name = name
        self.type = adapter_type

        self.state_machine = AdapterStateMachine(adapter_id, name)
        self.circuit_breaker = CircuitBreaker(name=f"{name}-cb")
        self.event_publisher = EventPublisher(nats_url, nats_password)
        self.metrics = AdapterMetrics(name, adapter_type.value)
        self.reconciler: BaseReconciler = self._create_reconciler(reconcile_interval)

        self._entity_cache: dict[str, BaseEntity] = {}

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def startup(self) -> None:
        self.state_machine.transition(AdapterState.CONNECTING, "startup")
        try:
            await self.event_publisher.connect()
        except Exception as exc:
            logger.warning("Adapter %s: NATS unavailable, continuing without events: %s", self.name, exc)

        try:
            await self.connect()
            self.state_machine.transition(AdapterState.ACTIVE, "connected")
            self.reconciler.start()
        except Exception as exc:
            logger.exception("Adapter %s failed to connect: %s", self.name, exc)
            self.state_machine.transition(AdapterState.FAILED, str(exc))
            # Report failed to core-service then start background retry loop
            try:
                from .state_reporter import report_failed
                await report_failed(self.id, str(exc))
            except Exception:
                pass
            asyncio.create_task(self._connect_retry_loop())

    async def _connect_retry_loop(self) -> None:
        """Retry connection with exponential backoff. Keeps adapter alive in FAILED state."""
        from .state_reporter import report_failed, report_active, report_connecting
        delay = 30
        while True:
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300)  # cap at 5 min
            logger.info("Adapter %s retrying connection...", self.name)
            self.state_machine.transition(AdapterState.RECOVERING, "retry")
            await report_connecting(self.id)
            try:
                await self.connect()
                self.state_machine.transition(AdapterState.ACTIVE, "reconnected")
                await report_active(self.id)
                self.reconciler.start()
                logger.info("Adapter %s reconnected successfully", self.name)
                return
            except Exception as exc:
                logger.warning("Adapter %s retry failed: %s", self.name, exc)
                self.state_machine.transition(AdapterState.FAILED, str(exc))
                await report_failed(self.id, str(exc))

    async def shutdown(self) -> None:
        self.reconciler.stop()
        await self.event_publisher.disconnect()
        self.state_machine.transition(AdapterState.DISCONNECTED, "shutdown")

    # ── Abstract interface ────────────────────────────────────────────────────

    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to external system. Raise on failure."""

    @abstractmethod
    async def collect_inventory(self) -> list[BaseEntity]:
        """Return full current inventory from external system."""

    @abstractmethod
    async def execute_operation(self, op: OperationRequest) -> OperationResult:
        """Execute a Day-2 operation. Must be idempotent."""

    @abstractmethod
    async def normalize(self, raw: Any) -> BaseEntity:
        """Convert vendor-specific object to canonical BaseEntity."""

    @abstractmethod
    def _create_reconciler(self, interval: int) -> BaseReconciler:
        """Return adapter-specific reconciler instance."""

    # ── HTTP API (mounted on FastAPI app) ─────────────────────────────────────

    def create_app(self) -> FastAPI:
        app = FastAPI(title=f"Zenith {self.name} Adapter", docs_url=None)

        @app.get("/health")
        async def health() -> dict:
            return {
                "adapter": self.name,
                "state": self.state_machine.state.value,
                "circuit_breaker": self.circuit_breaker.state.value,
                "health_score": self.metrics.health_score._value.get(),
            }

        @app.get("/metrics")
        async def metrics() -> Response:
            data, content_type = self.metrics.render()
            return Response(content=data, media_type=content_type)

        @app.post("/operations")
        async def execute_op(op: OperationRequest) -> OperationResult:
            if not self.state_machine.is_operational():
                return OperationResult(
                    operation_id=op.id,
                    status=OperationStatus.FAILED,
                    error_message=f"Adapter not operational: {self.state_machine.state.value}",
                )
            return await self.execute_operation(op)

        @app.post("/reconcile")
        async def trigger_reconcile() -> dict:
            """On-demand reconcile cycle (caller waits for completion)."""
            try:
                await self.reconciler.reconcile()
                return {"status": "ok", "adapter": self.name}
            except Exception as exc:
                logger.exception("Adapter %s on-demand reconcile failed", self.name)
                return {"status": "failed", "adapter": self.name, "error": str(exc)}

        return app
