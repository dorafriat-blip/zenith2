"""
Workload Discovery Engine.

Fetches DR-eligible entities from core-service and applies tag-based filters.

DR-eligible entity types:
  - virtual_machine    (VMware/Veeam-recoverable VMs)
  - datastore          (VMFS/NFS — recovered via storage activation)
  - volume             (ONTAP volumes)
  - replication_job    (SnapMirror relationships)
  - kubernetes_pod     (workloads tied to PVCs)

Filter rule shape:
{
  "include_tags":  ["env=prod", "tier=db"],
  "exclude_tags":  ["maintenance"],
  "match_mode":    "all" | "any",
  "entity_types":  ["virtual_machine", "volume", ...],
  "adapter_ids":   ["uuid", ...]   # optional
}

Tag matching:
  - case-insensitive against entity.all_tags (adapter tags + user_tags)
  - exact-token match: "env=prod" matches tag "env=prod" but not "env=prod-east"
  - match_mode="all" requires every include_tag to be present
  - match_mode="any" requires at least one include_tag to be present
  - any matching exclude_tag drops the entity
"""
from __future__ import annotations

import asyncio
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()

# Entity types eligible for DR plans
DR_ELIGIBLE_TYPES = {
    "virtual_machine",
    "datastore",
    "volume",
    "replication_job",
    "kubernetes_pod",
}

# Map entity_type -> core-service inventory endpoint
_TYPE_ENDPOINTS = {
    "virtual_machine":  "/api/v1/inventory/vms",
    "datastore":        "/api/v1/inventory/storage/datastores",
    "volume":           "/api/v1/inventory/storage/volumes",
    "replication_job":  "/api/v1/inventory/replication/jobs",
    "kubernetes_pod":   "/api/v1/inventory/kubernetes/pods",
}

# Tag source classification (best-effort by prefix/format)
_TAG_SOURCE_HINTS = {
    "vmware:":   "vmware",
    "vcenter:":  "vmware",
    "veeam:":    "veeam",
    "ontap:":    "ontap",
    "netapp:":   "ontap",
    "k8s:":      "kubernetes",
    "kube:":     "kubernetes",
}


class WorkloadDiscovery:
    def __init__(self, core_service_url: str) -> None:
        self._core = core_service_url

    # ── Public API ────────────────────────────────────────────────────────────

    async def discover(self, rule: dict) -> list[dict]:
        """Fetch all eligible entities matching the filter rule."""
        entity_types = rule.get("entity_types") or list(DR_ELIGIBLE_TYPES)
        entity_types = [t for t in entity_types if t in DR_ELIGIBLE_TYPES]

        all_entities = await self._fetch_types(entity_types)

        adapter_ids = set(rule.get("adapter_ids") or [])
        if adapter_ids:
            all_entities = [e for e in all_entities if e.get("source_adapter_id") in adapter_ids]

        name_query = (rule.get("name_query") or "").strip().lower()
        if name_query:
            all_entities = [e for e in all_entities if name_query in str(e.get("name") or "").lower()]

        include = self._normalize_tags(rule.get("include_tags") or [])
        exclude = self._normalize_tags(rule.get("exclude_tags") or [])
        mode    = (rule.get("match_mode") or "all").lower()

        matched = [
            e for e in all_entities
            if self._matches(self._entity_tags(e), include, exclude, mode)
        ]

        return [self._workload_dict(e) for e in matched]

    async def list_all_eligible(self) -> list[dict]:
        """Return every DR-eligible entity (no filtering) — used for tag catalog."""
        return await self._fetch_types(list(DR_ELIGIBLE_TYPES))

    async def tag_catalog(self) -> dict:
        """
        Returns:
        {
          "tags_by_source": {"vmware": [...], "veeam": [...], "ontap": [...], "user": [...], "other": [...]},
          "tag_counts":     {"env=prod": 12, ...},
          "all_tags":       ["env=prod", ...]
        }
        """
        entities = await self.list_all_eligible()

        by_source: dict[str, set[str]] = {
            "vmware": set(), "veeam": set(), "ontap": set(),
            "kubernetes": set(), "user": set(), "other": set(),
        }
        counts: dict[str, int] = {}

        for e in entities:
            adapter_tags = e.get("tags") or []
            user_tags    = e.get("user_tags") or []

            for tag in adapter_tags:
                src = self._classify_tag(tag)
                by_source[src].add(tag)
                counts[tag] = counts.get(tag, 0) + 1

            for tag in user_tags:
                by_source["user"].add(tag)
                counts[tag] = counts.get(tag, 0) + 1

        return {
            "tags_by_source": {k: sorted(v) for k, v in by_source.items() if v},
            "tag_counts":     counts,
            "all_tags":       sorted(counts.keys()),
        }

    # ── Filter logic ──────────────────────────────────────────────────────────

    @staticmethod
    def _normalize_tags(tags: list[str]) -> list[str]:
        return [t.strip().lower() for t in tags if t and t.strip()]

    @staticmethod
    def _entity_tags(entity: dict) -> set[str]:
        all_tags = entity.get("all_tags")
        if all_tags is None:
            all_tags = list({*(entity.get("tags") or []), *(entity.get("user_tags") or [])})
        return {str(t).lower() for t in all_tags}

    @staticmethod
    def _matches(tags: set[str], include: list[str], exclude: list[str], mode: str) -> bool:
        if any(t in tags for t in exclude):
            return False
        if not include:
            return True
        if mode == "any":
            return any(t in tags for t in include)
        return all(t in tags for t in include)  # default: all

    @staticmethod
    def _classify_tag(tag: str) -> str:
        low = tag.lower()
        for prefix, src in _TAG_SOURCE_HINTS.items():
            if low.startswith(prefix):
                return src
        return "other"

    # ── Output shape ──────────────────────────────────────────────────────────

    @staticmethod
    def _workload_dict(e: dict) -> dict:
        """Compact workload shape for wizard step 1."""
        return {
            "id":                e["id"],
            "type":              e["type"],
            "name":              e["name"],
            "status":            e.get("status"),
            "source_adapter_id": e.get("source_adapter_id"),
            "external_id":       e.get("external_id", ""),
            "tags":              e.get("tags") or [],
            "user_tags":         e.get("user_tags") or [],
            "all_tags":          e.get("all_tags") or list({*(e.get("tags") or []), *(e.get("user_tags") or [])}),
            "metadata":          e.get("metadata") or {},
            "last_seen_at":      e.get("last_seen_at"),
        }

    # ── HTTP helpers ──────────────────────────────────────────────────────────

    async def _fetch_types(self, types: list[str]) -> list[dict]:
        urls = [_TYPE_ENDPOINTS[t] for t in types if t in _TYPE_ENDPOINTS]
        if not urls:
            return []
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=20.0) as client:
                tasks = [client.get(u) for u in urls]
                resps = await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as exc:
            logger.error("workload_discovery.fetch_failed", error=str(exc))
            return []

        out: list[dict] = []
        for url, resp in zip(urls, resps):
            if isinstance(resp, Exception):
                logger.warning("workload_discovery.endpoint_error", url=url, error=str(resp))
                continue
            if not resp.is_success:
                logger.warning("workload_discovery.endpoint_status", url=url, status=resp.status_code)
                continue
            try:
                out.extend(resp.json())
            except Exception as exc:
                logger.warning("workload_discovery.parse_error", url=url, error=str(exc))
        return out
