from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base_adapter import BaseAdapter

logger = logging.getLogger(__name__)


class BaseReconciler(ABC):
    """
    Async reconciliation loop. Runs on a fixed interval.
    Adapters with event streams use this as a fallback correctness layer.
    Polling-only adapters (NetApp, network, backup) rely on it primarily.
    """

    def __init__(self, adapter: "BaseAdapter", interval_seconds: int = 300) -> None:
        self._adapter = adapter
        self._interval = interval_seconds
        self._task: asyncio.Task | None = None
        self._running = False

    def start(self) -> None:
        self._running = True
        self._task = asyncio.create_task(self._loop(), name=f"reconciler-{self._adapter.name}")

    def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()

    async def _loop(self) -> None:
        while self._running:
            try:
                await self.reconcile()
            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Reconcile failed for adapter %s", self._adapter.name)
            await asyncio.sleep(self._interval)

    @abstractmethod
    async def reconcile(self) -> None:
        """Collect full inventory, diff against cache, publish delta events."""
