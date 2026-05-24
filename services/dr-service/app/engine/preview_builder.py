"""
Preview Builder — orchestrates the wizard pipeline.

Pipeline:
  rule + timestamp
    ↓ WorkloadDiscovery.discover
  workloads
    ↓ RecoveryResolver.resolve_workload_set
  resolutions
    ↓ DependencyMapper.build_dependency_map + assign_stages
  preview_rows (one row per workload, merged + scored)
    ↓ build_execution_stages (optional, only on compile)
  stages + estimated_duration

Recoverability scoring (0-100 per workload):
  base = 100
  - status missing  → 0
  - status inconsistent → 25
  - consistency crash    → -20
  - consistency unknown  → -30
  - delta > critical (4h) → -30
  - delta > warn (1h)     → -15
  - recovery point newer than desired → -25
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import structlog

from .workload_discovery import WorkloadDiscovery
from .recovery_resolver import RecoveryResolver
from .dependency_mapper import DependencyMapper

logger = structlog.get_logger()

_WARN_DELTA_SECONDS = 3600       # keep aligned with recovery_resolver
_CRITICAL_DELTA_SECONDS = 14400


class PreviewBuilder:
    def __init__(self, core_service_url: str) -> None:
        self._core = core_service_url
        self._discovery = WorkloadDiscovery(core_service_url)
        self._resolver  = RecoveryResolver(core_service_url)
        self._mapper    = DependencyMapper(core_service_url)

    # ── Public API ────────────────────────────────────────────────────────────

    async def build_preview(
        self,
        rule: dict,
        desired_timestamp: datetime,
        explicit_entity_ids: list[str] | None = None,
        overrides: dict[str, dict] | None = None,
    ) -> dict:
        """
        Returns the wizard preview payload:
        {
          "workloads": [...],          # full workload objects
          "preview_rows": [...],       # one row per workload (table-ready)
          "dependencies": {id: [id]},
          "stage_assignment": {id: stage_int},
          "summary": {
            "total":     int,
            "resolved":  int,
            "missing":   int,
            "warnings":  int,
            "score":     int 0-100,
            "earliest_common": ISO | null
          },
          "rule": {...},
          "desired_timestamp": ISO
        }
        """
        overrides = overrides or {}

        if explicit_entity_ids is not None:
            # Explicit ID mode: skip rule, fetch only requested workloads
            workloads = await self._fetch_workloads_by_id(explicit_entity_ids)
        else:
            workloads = await self._discovery.discover(rule)

        if not workloads:
            return self._empty_preview(rule, desired_timestamp)

        entity_ids   = [w["id"] for w in workloads]
        entity_types = {w["id"]: w["type"] for w in workloads}
        workload_by_id = {w["id"]: w for w in workloads}

        # Resolve recovery points
        resolutions = await self._resolver.resolve_workload_set(entity_ids, desired_timestamp)
        resolution_by_id = {r["entity_id"]: r for r in resolutions}

        # Dependencies + stages
        dep_map = await self._mapper.build_dependency_map(entity_ids)
        stage_assignment = await self._mapper.assign_stages(entity_ids, entity_types)

        # Merge into preview rows
        rows = []
        for eid in entity_ids:
            w  = workload_by_id[eid]
            r  = resolution_by_id.get(eid) or self._missing_resolution(w)
            ov = overrides.get(eid)
            if ov:
                r = self._apply_override(r, ov, desired_timestamp)
            rows.append(self._build_row(w, r, dep_map.get(eid, []), stage_assignment.get(eid, 3),
                                        desired_timestamp))

        summary = self._summarize(rows)

        # Earliest common consistent point across resolved entities
        common = await self._resolver.find_common_consistent_point(entity_ids, desired_timestamp)
        summary["earliest_common"] = common.isoformat() if common else None

        return {
            "workloads":         workloads,
            "preview_rows":      rows,
            "dependencies":      dep_map,
            "stage_assignment":  stage_assignment,
            "summary":           summary,
            "rule":              rule,
            "desired_timestamp": desired_timestamp.isoformat(),
        }

    async def compile_plan(
        self,
        preview_rows: list[dict],
        pre_scripts: list[dict] | None = None,
        post_scripts: list[dict] | None = None,
    ) -> dict:
        """
        Convert approved preview rows into the executable plan structure.
        Returns: {resolved_workloads, stages, estimated_duration_seconds}
        """
        resolved = [self._row_to_resolved(r) for r in preview_rows if r.get("status") != "missing"]
        stages = self._mapper.build_execution_stages(
            resolved, pre_scripts or [], post_scripts or []
        )
        total_steps = sum(len(s["steps"]) for s in stages)
        est_duration = total_steps * 45  # ~45s per step

        return {
            "resolved_workloads":         resolved,
            "stages":                     stages,
            "estimated_duration_seconds": est_duration,
            "total_steps":                total_steps,
        }

    async def snap_to_common(
        self,
        rule: dict,
        desired_timestamp: datetime,
        explicit_entity_ids: list[str] | None = None,
    ) -> dict:
        """
        Find earliest common consistent point across the workload set,
        then rebuild the preview anchored to that timestamp.
        """
        if explicit_entity_ids is not None:
            workloads = await self._fetch_workloads_by_id(explicit_entity_ids)
        else:
            workloads = await self._discovery.discover(rule)

        entity_ids = [w["id"] for w in workloads]
        common = await self._resolver.find_common_consistent_point(entity_ids, desired_timestamp)
        if not common:
            # No common point — fall back to original timestamp
            preview = await self.build_preview(rule, desired_timestamp, explicit_entity_ids)
            preview["snap_status"] = "no_common_point"
            return preview

        preview = await self.build_preview(rule, common, explicit_entity_ids)
        preview["snap_status"]       = "snapped"
        preview["snapped_to"]        = common.isoformat()
        preview["original_timestamp"] = desired_timestamp.isoformat()
        return preview

    async def validate_plan(
        self,
        resolved_workloads: list[dict],
        desired_timestamp: datetime,
    ) -> dict:
        """
        Re-validate a previously approved plan against current inventory.
        Detects: missing entities, stale recovery points, adapter unavailability.
        """
        entity_ids = [w["entity_id"] for w in resolved_workloads]
        current    = await self._fetch_workloads_by_id(entity_ids)
        current_by_id = {w["id"]: w for w in current}

        issues = []
        for w in resolved_workloads:
            eid = w["entity_id"]
            if eid not in current_by_id:
                issues.append({"entity_id": eid, "severity": "critical",
                               "issue": "Workload no longer present in inventory"})
                continue
            curr = current_by_id[eid]
            if curr.get("status") not in ("active", None):
                issues.append({"entity_id": eid, "severity": "warning",
                               "issue": f"Workload status is {curr.get('status')}"})

        # Recheck recovery points
        fresh = await self._resolver.resolve_workload_set(entity_ids, desired_timestamp)
        fresh_by_id = {r["entity_id"]: r for r in fresh}
        for w in resolved_workloads:
            eid = w["entity_id"]
            fr  = fresh_by_id.get(eid)
            if not fr or fr["status"] == "missing":
                issues.append({"entity_id": eid, "severity": "critical",
                               "issue": "Recovery point no longer available"})
                continue
            old_rp = w.get("recovery_point") or {}
            new_rp = fr.get("recovery_point") or {}
            if old_rp.get("id") and new_rp.get("id") and old_rp["id"] != new_rp["id"]:
                issues.append({"entity_id": eid, "severity": "info",
                               "issue": "A newer recovery point is now available"})

        return {
            "valid":   not any(i["severity"] == "critical" for i in issues),
            "issues":  issues,
            "checked": len(resolved_workloads),
        }

    # ── Internal ──────────────────────────────────────────────────────────────

    async def _fetch_workloads_by_id(self, entity_ids: list[str]) -> list[dict]:
        """Fetch a fixed set of entities (used when plan has explicit IDs vs. dynamic rule)."""
        import asyncio
        import httpx

        out: list[dict] = []
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=20.0) as client:
                tasks = [client.get(f"/api/v1/inventory/entities/{eid}") for eid in entity_ids]
                resps = await asyncio.gather(*tasks, return_exceptions=True)
                for resp in resps:
                    if isinstance(resp, Exception):
                        continue
                    if resp.is_success:
                        out.append(WorkloadDiscovery._workload_dict(resp.json()))
        except Exception as exc:
            logger.warning("preview_builder.fetch_by_id_failed", error=str(exc))
        return out

    @staticmethod
    def _missing_resolution(workload: dict) -> dict:
        return {
            "entity_id":         workload["id"],
            "entity_name":       workload["name"],
            "entity_type":       workload["type"],
            "source_adapter_id": workload.get("source_adapter_id", ""),
            "external_id":       workload.get("external_id", ""),
            "status":            "missing",
            "recovery_point":    None,
            "delta_seconds":     None,
            "warnings":          ["No recovery points found for this workload"],
            "candidate_count":   0,
        }

    @staticmethod
    def _apply_override(resolution: dict, override: dict, desired: datetime) -> dict:
        """
        Apply per-object override.

        Override shape:
        {
          "recovery_point_id":   "...",        # opaque pointer to chosen point
          "recovery_point":      {timestamp, source, consistency, ...},
          "skip":                false           # if true, mark workload as excluded
        }
        """
        if override.get("skip"):
            return {**resolution, "status": "skipped",
                    "warnings": ["Workload excluded by user override"]}

        new_rp = override.get("recovery_point")
        if not new_rp:
            return resolution

        try:
            rp_ts = datetime.fromisoformat(new_rp["timestamp"].replace("Z", "+00:00"))
            delta = int(abs((rp_ts - desired).total_seconds()))
        except Exception:
            delta = resolution.get("delta_seconds") or 0

        warnings = ["Recovery point selected by user override"]
        if new_rp.get("consistency") == "crash":
            warnings.append("Crash-consistent — application consistency not guaranteed")
        if delta > _CRITICAL_DELTA_SECONDS:
            warnings.append(f"Recovery point is {delta // 3600}h from desired time")

        return {
            **resolution,
            "status":         "resolved",
            "recovery_point": {**new_rp, "delta_seconds": delta},
            "delta_seconds":  delta,
            "warnings":       warnings,
            "overridden":     True,
        }

    def _build_row(
        self,
        workload: dict,
        resolution: dict,
        dependencies: list[str],
        stage: int,
        desired: datetime,
    ) -> dict:
        rp = resolution.get("recovery_point") or {}
        delta = resolution.get("delta_seconds")
        return {
            "entity_id":         workload["id"],
            "entity_name":       workload["name"],
            "entity_type":       workload["type"],
            "source_adapter_id": workload.get("source_adapter_id", ""),
            "external_id":       workload.get("external_id", ""),
            "tags":              workload.get("all_tags", []),
            "metadata":          workload.get("metadata") or {},

            "requested_timestamp": desired.isoformat(),
            "recovery_point":      rp or None,
            "selected_timestamp":  rp.get("timestamp"),
            "delta_seconds":       delta,
            "delta_human":         self._human_delta(delta),
            "consistency":         rp.get("consistency"),
            "source":              rp.get("source"),

            "status":              resolution.get("status", "pending"),
            "warnings":            resolution.get("warnings", []),
            "candidate_count":     resolution.get("candidate_count", 0),
            "overridden":          resolution.get("overridden", False),

            "dependencies":        dependencies,
            "stage":               stage,

            "recoverability_score": self._score(resolution, desired),
        }

    @staticmethod
    def _score(resolution: dict, desired: datetime) -> int:
        if resolution.get("status") == "missing":
            return 0
        if resolution.get("status") == "inconsistent":
            return 25
        if resolution.get("status") == "skipped":
            return 0

        score = 100
        rp = resolution.get("recovery_point") or {}
        consistency = rp.get("consistency")
        if consistency == "crash":
            score -= 20
        elif consistency == "unknown":
            score -= 30

        delta = resolution.get("delta_seconds") or 0
        if delta > _CRITICAL_DELTA_SECONDS:
            score -= 30
        elif delta > _WARN_DELTA_SECONDS:
            score -= 15

        rp_ts = rp.get("timestamp")
        if rp_ts:
            try:
                ts = datetime.fromisoformat(rp_ts.replace("Z", "+00:00"))
                if ts > desired:
                    score -= 25
            except Exception:
                pass

        return max(0, min(100, score))

    @staticmethod
    def _human_delta(seconds: int | None) -> str | None:
        if seconds is None:
            return None
        if seconds < 60:
            return f"{seconds}s"
        if seconds < 3600:
            return f"{seconds // 60}m"
        if seconds < 86400:
            h = seconds // 3600
            m = (seconds % 3600) // 60
            return f"{h}h {m}m" if m else f"{h}h"
        d = seconds // 86400
        h = (seconds % 86400) // 3600
        return f"{d}d {h}h" if h else f"{d}d"

    @staticmethod
    def _summarize(rows: list[dict]) -> dict:
        total    = len(rows)
        resolved = sum(1 for r in rows if r["status"] == "resolved")
        missing  = sum(1 for r in rows if r["status"] == "missing")
        skipped  = sum(1 for r in rows if r["status"] == "skipped")
        warnings = sum(1 for r in rows if r.get("warnings"))
        avg_score = int(sum(r.get("recoverability_score", 0) for r in rows) / total) if total else 0
        return {
            "total":    total,
            "resolved": resolved,
            "missing":  missing,
            "skipped":  skipped,
            "warnings": warnings,
            "score":    avg_score,
        }

    @staticmethod
    def _row_to_resolved(row: dict) -> dict:
        """Convert a preview row to the resolved_workloads shape stored on the plan."""
        return {
            "entity_id":         row["entity_id"],
            "entity_name":       row["entity_name"],
            "entity_type":       row["entity_type"],
            "source_adapter_id": row.get("source_adapter_id", ""),
            "external_id":       row.get("external_id", ""),
            "recovery_point":    row.get("recovery_point"),
            "dependencies":      row.get("dependencies", []),
            "stage":             row.get("stage", 3),
            "warnings":          row.get("warnings", []),
            "status":            row.get("status", "pending"),
            "overridden":        row.get("overridden", False),
        }

    @staticmethod
    def _empty_preview(rule: dict, desired: datetime) -> dict:
        return {
            "workloads":         [],
            "preview_rows":      [],
            "dependencies":      {},
            "stage_assignment":  {},
            "summary":           {"total": 0, "resolved": 0, "missing": 0,
                                  "skipped": 0, "warnings": 0, "score": 0,
                                  "earliest_common": None},
            "rule":              rule,
            "desired_timestamp": desired.isoformat(),
        }
