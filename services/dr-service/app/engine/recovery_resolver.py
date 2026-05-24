"""
Recovery Point Resolution Engine.

For each workload entity + desired timestamp, locates the best available
recovery point across Veeam replicas, ONTAP snapshots, and SnapMirror.

Resolution priority:
  1. Application-consistent point at or before desired_timestamp
  2. Crash-consistent point at or before desired_timestamp
  3. Nearest point after desired_timestamp (with warning)
  4. No point found → status=missing
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()

# Lag thresholds for warnings
_WARN_DELTA_SECONDS = 3600      # 1h
_CRITICAL_DELTA_SECONDS = 14400  # 4h


class RecoveryPoint:
    def __init__(
        self, rp_id: str, timestamp: datetime, source: str,
        consistency: str, metadata: dict | None = None,
    ) -> None:
        self.id = rp_id
        self.timestamp = timestamp
        self.source = source          # veeam_replica | ontap_snapshot | snapmirror
        self.consistency = consistency  # application | crash | unknown
        self.metadata = metadata or {}


class WorkloadResolution:
    def __init__(self, entity: dict) -> None:
        self.entity_id = entity["id"]
        self.entity_name = entity["name"]
        self.entity_type = entity["type"]
        self.source_adapter_id = entity.get("source_adapter_id", "")
        self.external_id = entity.get("external_id", "")

        self.status = "pending"         # pending | resolved | missing | inconsistent
        self.recovery_point: dict | None = None
        self.delta_seconds: int | None = None
        self.warnings: list[str] = []
        self.all_candidates: list[dict] = []

    def to_dict(self) -> dict:
        return {
            "entity_id": self.entity_id,
            "entity_name": self.entity_name,
            "entity_type": self.entity_type,
            "source_adapter_id": self.source_adapter_id,
            "external_id": self.external_id,
            "status": self.status,
            "recovery_point": self.recovery_point,
            "delta_seconds": self.delta_seconds,
            "warnings": self.warnings,
            "candidate_count": len(self.all_candidates),
        }


class RecoveryResolver:
    def __init__(self, core_service_url: str) -> None:
        self._core = core_service_url

    # ── Public API ────────────────────────────────────────────────────────────

    async def resolve_workload_set(
        self,
        entity_ids: list[str],
        desired_timestamp: datetime,
    ) -> list[dict]:
        """Resolve recovery points for a set of workload entity IDs."""
        # Fetch all entities and backup data in parallel
        entities_map, restore_points, repl_jobs = await asyncio.gather(
            self._fetch_entities(entity_ids),
            self._fetch_all_restore_points(),
            self._fetch_replication_jobs(),
        )

        tasks = [
            self._resolve_single(entities_map[eid], desired_timestamp, restore_points, repl_jobs)
            for eid in entity_ids
            if eid in entities_map
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        out = []
        for r in results:
            if isinstance(r, Exception):
                logger.error("recovery_resolver.error", error=str(r))
            else:
                out.append(r.to_dict())
        return out

    async def find_common_consistent_point(
        self, entity_ids: list[str], desired_timestamp: datetime
    ) -> datetime | None:
        """Find the nearest timestamp where ALL workloads have a consistent point."""
        resolutions = await self.resolve_workload_set(entity_ids, desired_timestamp)
        timestamps = [
            datetime.fromisoformat(r["recovery_point"]["timestamp"])
            for r in resolutions
            if r["recovery_point"] and r["recovery_point"].get("timestamp")
        ]
        if not timestamps:
            return None
        return min(timestamps)  # Use the earliest (most conservative common point)

    # ── Internal ──────────────────────────────────────────────────────────────

    async def _resolve_single(
        self,
        entity: dict,
        desired_timestamp: datetime,
        restore_points: list[dict],
        repl_jobs: list[dict],
    ) -> WorkloadResolution:
        res = WorkloadResolution(entity)
        etype = entity["type"]

        if etype == "virtual_machine":
            candidates = self._veeam_candidates_for_vm(entity, restore_points)
        elif etype in ("volume", "datastore"):
            candidates = self._snapmirror_candidates_for_volume(entity, repl_jobs)
        elif etype == "replication_job":
            candidates = self._snapmirror_candidates_direct(entity)
        else:
            candidates = []

        res.all_candidates = [c.__dict__ for c in candidates]

        if not candidates:
            res.status = "missing"
            res.warnings.append("No recovery points found for this workload")
            return res

        best = self._select_best(candidates, desired_timestamp)
        delta = int(abs((best.timestamp - desired_timestamp).total_seconds()))

        res.status = "resolved"
        res.recovery_point = {
            "id": best.id,
            "timestamp": best.timestamp.isoformat(),
            "source": best.source,
            "consistency": best.consistency,
            "delta_seconds": delta,
        }
        res.delta_seconds = delta

        # Warnings
        if delta > _CRITICAL_DELTA_SECONDS:
            h = delta // 3600
            res.warnings.append(f"Recovery point is {h}h from desired time — large RPO gap")
        elif delta > _WARN_DELTA_SECONDS:
            m = delta // 60
            res.warnings.append(f"Recovery point is {m}m from desired time")

        if best.consistency == "crash":
            res.warnings.append("Crash-consistent recovery point — application consistency not guaranteed")
        if best.timestamp > desired_timestamp:
            res.warnings.append("Selected recovery point is NEWER than requested time")
        if best.consistency == "unknown":
            res.warnings.append("Consistency type unknown")

        return res

    def _veeam_candidates_for_vm(
        self, entity: dict, restore_points: list[dict]
    ) -> list[RecoveryPoint]:
        """Match Veeam restore_point entities to a VM by name."""
        vm_name = entity["name"].lower()
        candidates = []
        for rp in restore_points:
            rp_name = rp.get("name", "").lower()
            obj_name = (rp.get("metadata") or {}).get("object_name", "").lower()
            # Veeam restore point names are typically "VM Name @ YYYY-MM-DD"
            if vm_name in rp_name or (obj_name and vm_name in obj_name):
                ts_str = (rp.get("metadata") or {}).get("creation_time", "")
                if not ts_str:
                    ts_str = rp.get("created_at", "")
                try:
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    candidates.append(RecoveryPoint(
                        rp_id=rp["id"],
                        timestamp=ts,
                        source="veeam_replica",
                        consistency="application",  # Veeam application-aware by default
                        metadata={"restore_point_name": rp["name"]},
                    ))
                except Exception:
                    pass
        return candidates

    def _snapmirror_candidates_for_volume(
        self, entity: dict, repl_jobs: list[dict]
    ) -> list[RecoveryPoint]:
        """Find SnapMirror relationships protecting a volume, use lag as proxy for recovery point."""
        vol_name = entity["name"].lower()
        candidates = []
        for rel in repl_jobs:
            meta = rel.get("metadata") or {}
            src_vol = meta.get("source_volume", "").lower()
            dst_vol = meta.get("destination_volume", "").lower()
            if vol_name in (src_vol, dst_vol):
                # Use relationship's lag + last_seen as proxy for recovery point timestamp
                lag_min = meta.get("lag_minutes") or 0
                last_seen = rel.get("last_seen_at", rel.get("updated_at", ""))
                try:
                    ts = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
                    from datetime import timedelta
                    rp_ts = ts - timedelta(minutes=lag_min)
                    state = meta.get("state", "")
                    status = "crash" if state != "snapmirrored" else "application"
                    candidates.append(RecoveryPoint(
                        rp_id=rel["id"],
                        timestamp=rp_ts,
                        source="snapmirror",
                        consistency=status,
                        metadata={"relationship_id": rel["id"], "lag_minutes": lag_min, "state": state},
                    ))
                except Exception:
                    pass
        return candidates

    def _snapmirror_candidates_direct(self, entity: dict) -> list[RecoveryPoint]:
        """Use SnapMirror relationship entity itself as a recovery point."""
        meta = entity.get("metadata") or {}
        lag_min = meta.get("lag_minutes") or 0
        last_seen = entity.get("last_seen_at", entity.get("updated_at", ""))
        try:
            ts = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
            from datetime import timedelta
            rp_ts = ts - timedelta(minutes=lag_min)
            state = meta.get("state", "")
            return [RecoveryPoint(
                rp_id=entity["id"],
                timestamp=rp_ts,
                source="snapmirror",
                consistency="application" if state == "snapmirrored" else "crash",
                metadata=meta,
            )]
        except Exception:
            return []

    @staticmethod
    def _select_best(candidates: list[RecoveryPoint], desired: datetime) -> RecoveryPoint:
        before = [c for c in candidates if c.timestamp <= desired]
        after  = [c for c in candidates if c.timestamp >  desired]
        pool = before if before else after

        def score(c: RecoveryPoint) -> tuple:
            consistency_rank = 0 if c.consistency == "application" else 1 if c.consistency == "crash" else 2
            return (consistency_rank, abs((c.timestamp - desired).total_seconds()))

        return min(pool, key=score)

    # ── HTTP helpers ──────────────────────────────────────────────────────────

    async def _fetch_entities(self, entity_ids: list[str]) -> dict[str, dict]:
        out: dict[str, dict] = {}
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=15.0) as client:
                tasks = [client.get(f"/api/v1/inventory/entities/{eid}") for eid in entity_ids]
                responses = await asyncio.gather(*tasks, return_exceptions=True)
                for eid, resp in zip(entity_ids, responses):
                    if isinstance(resp, Exception):
                        continue
                    if resp.is_success:
                        out[eid] = resp.json()
        except Exception as e:
            logger.warning("recovery_resolver.fetch_entities_failed", error=str(e))
        return out

    async def _fetch_all_restore_points(self) -> list[dict]:
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=15.0) as client:
                resp = await client.get("/api/v1/inventory/backup/restore-points")
                if resp.is_success:
                    return resp.json()
        except Exception as e:
            logger.warning("recovery_resolver.fetch_restore_points_failed", error=str(e))
        return []

    async def _fetch_replication_jobs(self) -> list[dict]:
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=15.0) as client:
                resp = await client.get("/api/v1/inventory/replication/jobs")
                if resp.is_success:
                    return resp.json()
        except Exception as e:
            logger.warning("recovery_resolver.fetch_replication_jobs_failed", error=str(e))
        return []
