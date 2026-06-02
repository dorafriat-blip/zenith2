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

    @staticmethod
    def _name_match(vm_name: str, candidate: str) -> bool:
        """Case-insensitive bidirectional substring + suffix-stripped match.

        Tolerates Veeam naming where a replica's object name may differ from
        the source VM (e.g. 'DOR-CTRL' vs 'dor-ctrl-test').
        """
        if not vm_name or not candidate:
            return False
        a, b = vm_name.lower().strip(), candidate.lower().strip()
        if a == b or a in b or b in a:
            return True
        # Strip common Veeam suffixes
        import re
        suffix_re = re.compile(r"[-_\s]+(test|backup|replica|replication|copy|job|prod|dev)$")
        a2 = suffix_re.sub("", a)
        b2 = suffix_re.sub("", b)
        return bool(a2) and bool(b2) and (a2 == b2 or a2 in b2 or b2 in a2)

    def _veeam_candidates_for_vm(
        self, entity: dict, restore_points: list[dict]
    ) -> list[RecoveryPoint]:
        """Match Veeam REPLICA restore points to a VM by name.

        Failover plans operate against replicas only — backup-only restore
        points are excluded so the plan can't pick a non-failover-capable
        recovery point.
        """
        vm_name = entity["name"]
        candidates = []
        for rp in restore_points:
            meta = rp.get("metadata") or {}
            algo = str(meta.get("algorithm") or "").lower()
            tags = [str(t).lower() for t in (rp.get("tags") or [])]
            is_replica = ("replica" in algo) or ("replica" in tags)
            if not is_replica:
                continue
            rp_name = rp.get("name", "")
            obj_name = meta.get("object_name", "")
            if not (self._name_match(vm_name, rp_name) or self._name_match(vm_name, obj_name)):
                continue
            ts_str = meta.get("creation_time") or rp.get("created_at") or ""
            if not ts_str:
                continue
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            except Exception:
                continue
            consistency = meta.get("consistency") or "application"
            candidates.append(RecoveryPoint(
                rp_id=rp["id"],
                timestamp=ts,
                source="veeam_replica",
                consistency=consistency,
                metadata={"restore_point_name": rp_name, "algorithm": algo},
            ))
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
        """Pick the closest-in-time recovery point to `desired`.

        Priority:
          1. Smallest absolute time delta from desired (true "closest").
          2. Prefer at-or-before desired over after, when delta is identical.
          3. Prefer application > crash > unknown consistency only as a tie-break
             when two candidates fall within 5 minutes of each other.
        """
        tie_window = 300  # seconds

        def consistency_rank(c: RecoveryPoint) -> int:
            return 0 if c.consistency == "application" else 1 if c.consistency == "crash" else 2

        def score(c: RecoveryPoint) -> tuple:
            delta = abs((c.timestamp - desired).total_seconds())
            # Bucket by tie_window so close candidates rank by consistency,
            # while clearly closer ones always win.
            bucket = int(delta // tie_window)
            after_penalty = 1 if c.timestamp > desired else 0
            return (bucket, after_penalty, consistency_rank(c), delta)

        return min(candidates, key=score)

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
