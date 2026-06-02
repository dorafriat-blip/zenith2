"""
NetApp ONTAP REST API client.
Polling-based (no event streaming by default).
Optional EMS event ingestion for state changes.
"""
from __future__ import annotations

import ssl
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()


class ONTAPClient:
    def __init__(self, host: str, username: str, password: str, verify_ssl: bool = False) -> None:
        self._base = f"https://{host}/api"
        self._auth = (username, password)
        self._verify = verify_ssl
        self._client: httpx.AsyncClient | None = None

    async def connect(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self._base,
            auth=self._auth,
            verify=self._verify,
            timeout=30.0,
            headers={"Accept": "application/json"},
        )
        # Test connectivity
        resp = await self._client.get("/cluster")
        resp.raise_for_status()
        info = resp.json()
        logger.info("ontap.connected", cluster=info.get("name"), version=info.get("version", {}).get("full"))

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()

    async def get_cluster_info(self) -> dict:
        resp = await self._client.get("/cluster")
        resp.raise_for_status()
        return resp.json()

    async def get_volumes(self) -> list[dict]:
        resp = await self._client.get(
            "/storage/volumes"
            "?fields=name,uuid,state,svm,style,space,snapshot_count,snapshot_policy"
            "&return_records=true&max_records=10000"
        )
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def get_luns(self) -> list[dict]:
        resp = await self._client.get("/storage/luns?return_records=true&max_records=10000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def get_aggregates(self) -> list[dict]:
        resp = await self._client.get("/storage/aggregates?fields=name,uuid,state,space&return_records=true&max_records=1000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def expand_volume(self, volume_uuid: str, new_size_bytes: int) -> None:
        resp = await self._client.patch(f"/storage/volumes/{volume_uuid}", json={"space": {"size": new_size_bytes}})
        resp.raise_for_status()

    async def create_snapshot(self, volume_uuid: str, name: str) -> None:
        resp = await self._client.post(f"/storage/volumes/{volume_uuid}/snapshots", json={"name": name})
        resp.raise_for_status()

    async def restore_snapshot(self, volume_uuid: str, snapshot_uuid: str) -> None:
        resp = await self._client.patch(
            f"/storage/volumes/{volume_uuid}",
            json={"restore_to": {"snapshot": {"uuid": snapshot_uuid}}},
        )
        resp.raise_for_status()

    async def get_snapmirror_relationships(self) -> list[dict]:
        resp = await self._client.get("/snapmirror/relationships?fields=uuid,state,source,destination,healthy,lag_time,policy&return_records=true&max_records=1000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def get_volume_snapshots(self, volume_uuid: str) -> list[dict]:
        resp = await self._client.get(
            f"/storage/volumes/{volume_uuid}/snapshots",
            params={"fields": "uuid,name,create_time,owners,snapmirror_label", "return_records": "true", "max_records": "500"},
        )
        if not resp.is_success:
            return []
        return resp.json().get("records", [])

    async def break_snapmirror(self, relationship_uuid: str) -> None:
        resp = await self._client.patch(
            f"/snapmirror/relationships/{relationship_uuid}",
            json={"state": "broken_off"},
        )
        resp.raise_for_status()
        # SnapMirror transitions are async — wait for job completion
        await self._wait_for_snapmirror_job(resp)

    async def resync_snapmirror(self, relationship_uuid: str) -> None:
        resp = await self._client.patch(
            f"/snapmirror/relationships/{relationship_uuid}",
            json={"state": "snapmirrored"},
        )
        resp.raise_for_status()
        await self._wait_for_snapmirror_job(resp)

    async def _wait_for_snapmirror_job(self, resp) -> None:
        """Poll async job returned by SnapMirror PATCH if present."""
        import asyncio
        try:
            body = resp.json()
            job_href = (body.get("job") or {}).get("_links", {}).get("self", {}).get("href")
            if not job_href:
                return
            for _ in range(30):
                await asyncio.sleep(3)
                job_resp = await self._client.get(job_href)
                if not job_resp.is_success:
                    return
                state = job_resp.json().get("state", "")
                if state in ("success", "failure", "error"):
                    if state != "success":
                        raise RuntimeError(f"SnapMirror job failed: {job_resp.json().get('message')}")
                    return
        except Exception:
            pass  # Best-effort wait

    async def get_igroups(self, svm_name: str | None = None) -> list[dict]:
        params = "fields=uuid,name,svm&return_records=true&max_records=1000"
        if svm_name:
            params += f"&svm.name={svm_name}"
        resp = await self._client.get(f"/protocols/san/igroups?{params}")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def map_lun(self, lun_uuid: str, igroup_name: str, svm_name: str) -> None:
        body = {
            "lun": {"uuid": lun_uuid},
            "igroup": {"name": igroup_name, "svm": {"name": svm_name}},
        }
        resp = await self._client.post("/protocols/san/lun-maps", json=body)
        resp.raise_for_status()

    async def unmap_lun(self, lun_uuid: str, igroup_name: str, svm_name: str) -> None:
        # Find igroup UUID by name+svm
        igroups = await self.get_igroups(svm_name)
        igroup = next((ig for ig in igroups if ig.get("name") == igroup_name), None)
        if not igroup:
            raise ValueError(f"igroup {igroup_name!r} not found in SVM {svm_name!r}")
        igroup_uuid = igroup["uuid"]
        resp = await self._client.delete(f"/protocols/san/lun-maps/{igroup_uuid}/{lun_uuid}")
        resp.raise_for_status()

    async def get_perf_metrics(self, volume_uuid: str, duration: str = "PT5M") -> dict:
        resp = await self._client.get(
            f"/storage/volumes/{volume_uuid}/metrics",
            params={"duration": duration},
        )
        if resp.status_code != 200:
            return {}
        return resp.json()
