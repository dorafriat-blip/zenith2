"""
Dependency mapping engine.

Builds a dependency graph between workloads so the orchestrator
can determine execution order and detect missing dependencies.

Relationships tracked:
  VM      → datastore  (runs_on / uses)
  volume  → SnapMirror (source)
  VM      → restore_point (protected_by)
"""
from __future__ import annotations

from typing import Any
import httpx
import structlog

logger = structlog.get_logger()


class DependencyMapper:
    def __init__(self, core_service_url: str) -> None:
        self._core = core_service_url

    async def build_dependency_map(self, entity_ids: list[str]) -> dict[str, list[str]]:
        """
        Returns {entity_id: [dependency_entity_ids]}.
        Only includes dependencies that are themselves in entity_ids or discoverable.
        """
        entities = await self._fetch_entities_batch(entity_ids)
        dep_map: dict[str, list[str]] = {eid: [] for eid in entity_ids}

        # Fetch all inventory data needed for mapping
        vms       = await self._fetch_typed("virtual_machine")
        volumes   = await self._fetch_typed("volume")
        repl_jobs = await self._fetch_typed("replication_job")

        # Build lookup tables
        volume_by_name    = {e["name"].lower(): e["id"] for e in volumes}
        repl_by_src_vol   = {
            (e.get("metadata") or {}).get("source_volume", "").lower(): e["id"]
            for e in repl_jobs
        }

        for eid in entity_ids:
            entity = entities.get(eid)
            if not entity:
                continue
            etype = entity["type"]
            meta  = entity.get("metadata") or {}

            if etype == "virtual_machine":
                # VM depends on its datastore
                datastore = meta.get("datastore", "").lower()
                if datastore and datastore in volume_by_name:
                    vol_id = volume_by_name[datastore]
                    if vol_id not in dep_map[eid]:
                        dep_map[eid].append(vol_id)
                    # Auto-add volume to entity_ids if not already there
                    if vol_id not in dep_map:
                        dep_map[vol_id] = []

            elif etype in ("volume", "datastore"):
                # Volume depends on its SnapMirror relationship (if any)
                vol_name = entity["name"].lower()
                if vol_name in repl_by_src_vol:
                    repl_id = repl_by_src_vol[vol_name]
                    if repl_id not in dep_map[eid]:
                        dep_map[eid].append(repl_id)
                    if repl_id not in dep_map:
                        dep_map[repl_id] = []

        return dep_map

    async def assign_stages(
        self, entity_ids: list[str], entity_types: dict[str, str]
    ) -> dict[str, int]:
        """
        Assign execution stages based on entity type and dependencies.
        Returns {entity_id: stage_number}.

        Stage 1: SnapMirror relationships (break mirror / activate storage)
        Stage 2: Volumes / datastores (activate after storage)
        Stage 3: Infrastructure VMs (DNS, AD, etc.)
        Stage 4: Application VMs
        Stage 5: Post-validation
        """
        stages: dict[str, int] = {}
        for eid in entity_ids:
            etype = entity_types.get(eid, "")
            if etype == "replication_job":
                stages[eid] = 1
            elif etype in ("volume", "datastore", "lun"):
                stages[eid] = 2
            elif etype == "virtual_machine":
                stages[eid] = 3  # Default; infrastructure vs app distinction requires tags
            else:
                stages[eid] = 3
        return stages

    def build_execution_stages(
        self, resolved_workloads: list[dict], pre_scripts: list, post_scripts: list
    ) -> list[dict]:
        """
        Builds the ordered stages list from resolved workloads.
        Each stage contains the steps to execute in that stage.
        """
        stages: dict[int, list[dict]] = {}

        for w in resolved_workloads:
            if w["status"] == "missing":
                continue  # Skip unresolvable workloads

            etype  = w["entity_type"]
            stage  = w.get("stage", 3)
            rp     = w.get("recovery_point") or {}
            params = {
                "source_id": w["entity_id"],
                "external_id": w["external_id"],
                "recovery_point_id": rp.get("id", ""),
                "source_adapter_id": w["source_adapter_id"],
            }

            if etype == "replication_job":
                step = {
                    "type": "storage.break_mirror",
                    "name": f"Break SnapMirror: {w['entity_name']}",
                    "entity_id": w["entity_id"],
                    "adapter_id": w["source_adapter_id"],
                    "params": params,
                    "max_retries": 2,
                    "rollback_type": "storage.resync_mirror",
                }
            elif etype in ("volume", "datastore"):
                step = {
                    "type": "storage.restore",
                    "name": f"Activate volume: {w['entity_name']}",
                    "entity_id": w["entity_id"],
                    "adapter_id": w["source_adapter_id"],
                    "params": {**params, "volume_uuid": w["external_id"]},
                    "max_retries": 2,
                    "rollback_type": None,
                }
            elif etype == "virtual_machine":
                if rp.get("source") == "veeam_replica":
                    step = {
                        "type": "backup.instant_recovery",
                        "name": f"Recover VM: {w['entity_name']}",
                        "entity_id": w["entity_id"],
                        "adapter_id": w["source_adapter_id"],
                        "params": {
                            **params,
                            "source_id": rp.get("id", ""),
                            "vm_name": w["entity_name"] + "-DR",
                        },
                        "max_retries": 1,
                        "rollback_type": None,
                    }
                else:
                    step = {
                        "type": "vm.power_on",
                        "name": f"Power on VM: {w['entity_name']}",
                        "entity_id": w["entity_id"],
                        "adapter_id": w["source_adapter_id"],
                        "params": {**params, "moref": w["external_id"]},
                        "max_retries": 2,
                        "rollback_type": "vm.power_off",
                    }
            else:
                continue

            stages.setdefault(stage, []).append(step)

        result = []
        stage_names = {
            1: "Storage Preparation",
            2: "Volume Activation",
            3: "VM Recovery",
            4: "Application Stack",
            5: "Validation",
        }

        if pre_scripts:
            result.append({"stage": 0, "name": "Pre-Execution Scripts", "steps": [
                {"type": "run_script", "name": s.get("name", "pre-script"), "params": s}
                for s in pre_scripts
            ]})

        for stage_num in sorted(stages.keys()):
            result.append({
                "stage": stage_num,
                "name": stage_names.get(stage_num, f"Stage {stage_num}"),
                "steps": stages[stage_num],
            })

        if post_scripts:
            result.append({"stage": 99, "name": "Post-Execution Scripts", "steps": [
                {"type": "run_script", "name": s.get("name", "post-script"), "params": s}
                for s in post_scripts
            ]})

        return result

    async def _fetch_entities_batch(self, entity_ids: list[str]) -> dict[str, dict]:
        out: dict[str, dict] = {}
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=15.0) as client:
                import asyncio
                tasks = [client.get(f"/api/v1/inventory/entities/{eid}") for eid in entity_ids]
                resps = await asyncio.gather(*tasks, return_exceptions=True)
                for eid, resp in zip(entity_ids, resps):
                    if not isinstance(resp, Exception) and resp.is_success:
                        out[eid] = resp.json()
        except Exception as e:
            logger.warning("dependency_mapper.fetch_failed", error=str(e))
        return out

    async def _fetch_typed(self, entity_type: str) -> list[dict]:
        endpoints = {
            "virtual_machine": "/api/v1/inventory/vms",
            "volume": "/api/v1/inventory/storage/volumes",
            "replication_job": "/api/v1/inventory/replication/jobs",
        }
        url = endpoints.get(entity_type)
        if not url:
            return []
        try:
            async with httpx.AsyncClient(base_url=self._core, timeout=15.0) as client:
                resp = await client.get(url)
                if resp.is_success:
                    return resp.json()
        except Exception:
            pass
        return []
