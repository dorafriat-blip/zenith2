"""
Pull /metrics from each registered adapter container.
Forward to VictoriaMetrics via remote_write (protobuf) or write API.
Metrics NEVER go through NATS.
"""
from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone

import httpx
import structlog

VICTORIA_METRICS_URL = os.environ.get("VICTORIA_METRICS_URL", "http://victoria-metrics:8428")
CORE_SERVICE_URL = os.environ.get("CORE_SERVICE_URL", "http://core-service:8001")

logger = structlog.get_logger()

_task: asyncio.Task | None = None
_scrape_interval = int(os.environ.get("SCRAPE_INTERVAL_SECONDS", "30"))


async def start_scraper() -> None:
    global _task
    _task = asyncio.create_task(_scrape_loop(), name="metrics-scraper")
    logger.info("metrics_scraper.started", interval=_scrape_interval)


async def stop_scraper() -> None:
    if _task:
        _task.cancel()


async def _scrape_loop() -> None:
    while True:
        try:
            await _scrape_all()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("metrics_scraper.loop_error")
        await asyncio.sleep(_scrape_interval)


async def _scrape_all() -> None:
    adapters = await _fetch_adapters()
    if not adapters:
        return

    async with httpx.AsyncClient(timeout=10.0) as client:
        tasks = [_scrape_adapter(client, a) for a in adapters]
        await asyncio.gather(*tasks, return_exceptions=True)


async def _fetch_adapters() -> list[dict]:
    try:
        async with httpx.AsyncClient(base_url=CORE_SERVICE_URL, timeout=5.0) as client:
            resp = await client.get("/api/v1/adapters")
            resp.raise_for_status()
            return [a for a in resp.json() if a.get("state") in ("active", "degraded")]
    except Exception as exc:
        logger.warning("metrics_scraper.fetch_adapters_failed", error=str(exc))
        return []


async def _scrape_adapter(client: httpx.AsyncClient, adapter: dict) -> None:
    metrics_endpoint = adapter.get("metrics_endpoint", "")
    adapter_name = adapter.get("name", "unknown")
    if not metrics_endpoint:
        return

    try:
        resp = await client.get(metrics_endpoint)
        resp.raise_for_status()
        prometheus_text = resp.text
        await _forward_to_victoria(client, prometheus_text, adapter_name)
        logger.debug("metrics_scraper.scraped", adapter=adapter_name, bytes=len(prometheus_text))
    except Exception as exc:
        logger.warning("metrics_scraper.scrape_failed", adapter=adapter_name, error=str(exc))


async def _forward_to_victoria(client: httpx.AsyncClient, prometheus_text: str, adapter_name: str) -> None:
    """
    VictoriaMetrics accepts Prometheus text format directly via /api/v1/import/prometheus.
    No protobuf encoding needed.
    """
    try:
        import httpx as _httpx
        async with _httpx.AsyncClient(base_url=VICTORIA_METRICS_URL, timeout=10.0) as vm_client:
            await vm_client.post(
                "/api/v1/import/prometheus",
                content=prometheus_text.encode(),
                headers={"Content-Type": "text/plain"},
                params={"extra_label": f"adapter={adapter_name}"},
            )
    except Exception as exc:
        logger.warning("metrics_scraper.forward_failed", adapter=adapter_name, error=str(exc))
