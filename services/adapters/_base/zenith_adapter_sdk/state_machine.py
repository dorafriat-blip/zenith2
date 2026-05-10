from __future__ import annotations

import logging
from datetime import datetime, timezone

from .schemas.base import AdapterState

logger = logging.getLogger(__name__)

_VALID_TRANSITIONS: dict[AdapterState, set[AdapterState]] = {
    AdapterState.DISCONNECTED: {AdapterState.CONNECTING},
    AdapterState.CONNECTING: {AdapterState.ACTIVE, AdapterState.FAILED},
    AdapterState.ACTIVE: {AdapterState.DEGRADED, AdapterState.RECONCILING, AdapterState.FAILED, AdapterState.DISCONNECTED},
    AdapterState.DEGRADED: {AdapterState.ACTIVE, AdapterState.RECONCILING, AdapterState.FAILED, AdapterState.RECOVERING},
    AdapterState.RECONCILING: {AdapterState.ACTIVE, AdapterState.DEGRADED, AdapterState.FAILED},
    AdapterState.FAILED: {AdapterState.RECOVERING, AdapterState.DISCONNECTED},
    AdapterState.RECOVERING: {AdapterState.CONNECTING, AdapterState.FAILED},
}


class AdapterStateMachine:
    def __init__(self, adapter_id: str, adapter_name: str) -> None:
        self.adapter_id = adapter_id
        self.adapter_name = adapter_name
        self._state = AdapterState.DISCONNECTED
        self._state_entered_at = datetime.now(timezone.utc)
        self._previous_state: AdapterState | None = None

    @property
    def state(self) -> AdapterState:
        return self._state

    @property
    def state_entered_at(self) -> datetime:
        return self._state_entered_at

    def transition(self, new_state: AdapterState, reason: str = "") -> bool:
        allowed = _VALID_TRANSITIONS.get(self._state, set())
        if new_state not in allowed:
            logger.warning(
                "Invalid transition %s → %s for adapter %s",
                self._state.value, new_state.value, self.adapter_name,
            )
            return False

        self._previous_state = self._state
        self._state = new_state
        self._state_entered_at = datetime.now(timezone.utc)
        logger.info(
            "Adapter %s: %s → %s%s",
            self.adapter_name,
            self._previous_state.value,
            new_state.value,
            f" ({reason})" if reason else "",
        )
        return True

    def is_operational(self) -> bool:
        return self._state in {AdapterState.ACTIVE, AdapterState.DEGRADED, AdapterState.RECONCILING}
