from __future__ import annotations

from prometheus_client import (
    Counter, Gauge, Histogram, CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST
)


class AdapterMetrics:
    """Prometheus metrics exposed on /metrics endpoint. Never flows through NATS."""

    def __init__(self, adapter_name: str, adapter_type: str) -> None:
        self.registry = CollectorRegistry()
        labels = {"adapter": adapter_name, "adapter_type": adapter_type}

        self.inventory_total = Gauge(
            "zenith_adapter_inventory_total",
            "Total entities in local inventory cache",
            ["entity_type"],
            registry=self.registry,
        )
        self.event_lag_seconds = Gauge(
            "zenith_adapter_event_lag_seconds",
            "Age of most recently processed event",
            registry=self.registry,
        )
        self.operation_total = Counter(
            "zenith_adapter_operation_total",
            "Total Day-2 operations executed",
            ["operation_type", "status"],
            registry=self.registry,
        )
        self.operation_duration_seconds = Histogram(
            "zenith_adapter_operation_duration_seconds",
            "Duration of Day-2 operations",
            ["operation_type"],
            registry=self.registry,
        )
        self.api_error_total = Counter(
            "zenith_adapter_api_error_total",
            "Total API errors from external system",
            ["error_type"],
            registry=self.registry,
        )
        self.health_score = Gauge(
            "zenith_adapter_health_score",
            "Current adapter health score (0.0 - 1.0)",
            registry=self.registry,
        )
        self.circuit_breaker_state = Gauge(
            "zenith_adapter_circuit_breaker_open",
            "1 if circuit breaker is open, 0 if closed",
            registry=self.registry,
        )
        self.reconcile_duration_seconds = Histogram(
            "zenith_adapter_reconcile_duration_seconds",
            "Duration of full reconciliation cycle",
            registry=self.registry,
        )

    def entity_gauge(self, metric_name: str, description: str, label_names: list[str]) -> Gauge:
        """Register (or return existing) a per-entity gauge in this adapter's registry."""
        full_name = f"zenith_{metric_name}"
        # Check if already registered
        for collector in list(self.registry._names_to_collectors.keys()):
            if collector == full_name:
                return self.registry._names_to_collectors[collector]
        return Gauge(full_name, description, label_names, registry=self.registry)

    def render(self) -> tuple[bytes, str]:
        return generate_latest(self.registry), CONTENT_TYPE_LATEST
